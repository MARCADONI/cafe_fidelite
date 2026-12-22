from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import models
from django.db import transaction
from django.utils import timezone

from .models import Promotion
from .services_succursales import est_gerant
from .services_succursales import est_proprietaire
from .services_succursales import obtenir_succursales_autorisees


def obtenir_promotion_applicable(
    succursale,
    date_operation=None,
):
    """
    Retourne une seule promotion applicable.

    Les promotions ne se cumulent pas. L'ordre est déterministe :
    nombre d'étampes décroissant, promotion locale avant globale,
    puis identifiant croissant.
    """

    if date_operation is None:
        date_operation = timezone.now()

    if timezone.is_naive(date_operation):
        msg = "La date d'une opération doit inclure un fuseau horaire."
        raise ValueError(
            msg,
        )

    promotions = (
        Promotion.objects.filter(
            est_terminee=False,
            date_debut__lte=date_operation,
        )
        .exclude(
            date_terminaison__lte=date_operation,
        )
        .filter(
            models.Q(succursale__isnull=True) | models.Q(succursale=succursale),
        )
    )

    temporaires = promotions.filter(
        type_promotion=Promotion.TypePromotion.TEMPORAIRE,
        date_fin__gte=date_operation,
    )

    recurentes = promotions.filter(
        type_promotion=Promotion.TypePromotion.RECURRENTE,
    ).filter(
        models.Q(date_fin__isnull=True) | models.Q(date_fin__gte=date_operation),
    )

    date_locale = timezone.localtime(
        date_operation,
        ZoneInfo("America/Toronto"),
    )
    recurentes = recurentes.filter(
        jour_semaine=date_locale.weekday(),
    )

    candidates = []
    seen = set()
    for promotion in list(temporaires) + list(recurentes):
        if promotion.pk not in seen:
            seen.add(promotion.pk)
            candidates.append(promotion)

    candidates = sorted(
        candidates,
        key=lambda promotion: (
            -promotion.nombre_etampes,
            0 if promotion.succursale_id is not None else 1,
            promotion.pk,
        ),
    )

    return candidates[0] if candidates else None


def obtenir_nombre_etampes_pour_achat(
    succursale,
    date_operation=None,
):
    """
    Retourne le nombre d'étampes attribué par une promotion,
    ou une étampe normale lorsqu'aucune promotion ne s'applique.
    """

    promotion = obtenir_promotion_applicable(
        succursale,
        date_operation=date_operation,
    )

    if promotion is None:
        return 1

    return promotion.nombre_etampes


def verifier_permission_promotion(
    utilisateur,
    succursale=None,
):
    if utilisateur is None or not utilisateur.is_authenticated:
        msg = "Utilisateur non authentifié."
        raise PermissionDenied(msg)

    if est_proprietaire(utilisateur):
        return

    if not est_gerant(utilisateur):
        msg = "Seul un gérant ou un propriétaire peut gérer une promotion."
        raise PermissionDenied(
            msg,
        )

    if succursale is None:
        msg = "Un gérant ne peut gérer que les promotions locales."
        raise PermissionDenied(
            msg,
        )

    autorisees = obtenir_succursales_promotion(
        utilisateur,
    )
    if not autorisees.filter(pk=succursale.pk).exists():
        msg = "Promotion hors de la succursale autorisée."
        raise PermissionDenied(
            msg,
        )


def obtenir_succursales_promotion(utilisateur):
    return obtenir_succursales_autorisees(utilisateur)


@transaction.atomic
def creer_promotion(
    *,
    utilisateur,
    promotion,
):
    verifier_permission_promotion(
        utilisateur,
        promotion.succursale,
    )

    if promotion.pk is not None:
        msg = "Une nouvelle promotion ne doit pas déjà être enregistrée."
        raise ValidationError(msg)

    if timezone.is_naive(promotion.date_debut):
        msg = "La date de début doit inclure un fuseau horaire."
        raise ValidationError(
            msg,
        )

    fuseau = ZoneInfo("America/Toronto")
    debut_local = timezone.localtime(promotion.date_debut, fuseau)
    aujourd_hui = timezone.localdate(timezone.now(), fuseau)
    if debut_local.date() < aujourd_hui:
        msg = "Une promotion ne peut pas être créée rétroactivement."
        raise ValidationError(
            msg,
        )

    promotion.cree_par = utilisateur
    promotion.full_clean()
    promotion.save()
    return promotion


@transaction.atomic
def modifier_promotion(promotion_id, utilisateur, **changements):
    promotion = Promotion.objects.select_for_update().get(pk=promotion_id)
    if promotion.est_terminee:
        msg = "Une promotion terminée ne peut pas être réactivée ou modifiée."
        raise ValidationError(
            msg,
        )
    verifier_permission_promotion(
        utilisateur,
        promotion.succursale,
    )

    if (
        not est_proprietaire(utilisateur)
        and "succursale" in changements
        and changements["succursale"] != promotion.succursale
    ):
        msg = "Un gérant ne peut pas changer la succursale d'une promotion."
        raise PermissionDenied(
            msg,
        )

    if "date_debut" in changements:
        if changements["date_debut"] != promotion.date_debut:
            msg = (
                "La date de début d'une promotion existante ne peut pas être modifiée."
            )
            raise ValidationError(
                msg,
            )

    for champ, valeur in changements.items():
        if hasattr(promotion, champ):
            setattr(promotion, champ, valeur)

    promotion.full_clean()
    promotion.save()
    return promotion


@transaction.atomic
def terminer_promotion(
    promotion_id,
    utilisateur,
    date_terminaison=None,
):
    promotion = Promotion.objects.select_for_update().get(pk=promotion_id)
    verifier_permission_promotion(
        utilisateur,
        promotion.succursale,
    )

    if promotion.est_terminee:
        msg = "Cette promotion est déjà terminée."
        raise ValidationError(
            msg,
        )

    date_effective = date_terminaison or timezone.now()
    if timezone.is_naive(date_effective):
        msg = "La date de terminaison doit inclure un fuseau horaire."
        raise ValidationError(
            msg,
        )
    if date_effective > timezone.now():
        msg = "Une terminaison anticipée doit être effective immédiatement."
        raise ValidationError(
            msg,
        )

    promotion.terminer(date_effective)
    promotion.full_clean()
    promotion.save(
        update_fields=[
            "est_terminee",
            "date_terminaison",
        ],
    )
    return promotion
