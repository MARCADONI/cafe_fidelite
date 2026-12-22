from datetime import datetime
from datetime import time
from datetime import timedelta
from fractions import Fraction

from django.utils import timezone

from .models import Achat
from .models import EmissionCarte


def generer_rapport(date_debut, date_fin, succursale=None):
    """
    Calcule les statistiques nettes pour une periode.

    Si une succursale est fournie :
        rapport de cette succursale.

    Si succursale=None :
        rapport global du reseau.

    Les transactions annulees sont exclues.
    """

    if date_debut > date_fin:
        msg = "La date de debut doit preceder la date de fin."
        raise ValueError(
            msg,
        )

    # 1. Determiner les bornes horaires

    fuseau = timezone.get_current_timezone()

    debut = timezone.make_aware(
        datetime.combine(date_debut, time.min),
        fuseau,
    )

    fin_exclusive = timezone.make_aware(
        datetime.combine(
            date_fin + timedelta(days=1),
            time.min,
        ),
        fuseau,
    )

    # 2. Recuperer les achats non annules

    achats = Achat.objects.filter(
        date_achat__gte=debut,
        date_achat__lt=fin_exclusive,
        annulation__isnull=True,
    )

    # 3. Recuperer les ventes non annulees

    emissions = EmissionCarte.objects.filter(
        date_emission__gte=debut,
        date_emission__lt=fin_exclusive,
        annulation__isnull=True,
        annulee=False,
    )

    # 4. Filtrer par succursale

    if succursale is not None:
        achats = achats.filter(
            succursale=succursale,
        )

        emissions = emissions.filter(
            succursale=succursale,
        )

    # 5. Calculer les statistiques

    cafes_payants = achats.filter(
        type_achat=Achat.TypeAchat.PAYANT,
    ).count()

    cafes_gratuits = achats.filter(
        type_achat=Achat.TypeAchat.GRATUIT_FIDELITE,
    ).count()

    cafes_prepayes = achats.filter(
        type_achat=Achat.TypeAchat.PREPAYE,
    ).count()

    cartes_vendues = emissions.count()

    total_cafes = cafes_payants + cafes_gratuits + cafes_prepayes

    # 6. Retourner le rapport

    return {
        "date_debut": date_debut,
        "date_fin": date_fin,
        "succursale": succursale,
        "cafes_payants": cafes_payants,
        "cafes_gratuits": cafes_gratuits,
        "cafes_prepayes": cafes_prepayes,
        "cartes_vendues": cartes_vendues,
        "total_cafes": total_cafes,
    }


def generer_rapport_promotions(
    date_debut,
    date_fin,
    succursale=None,
):
    """
    Calcule les statistiques promotionnelles nettes.

    Les achats sont inclus par leurs effets historiques. Les bonus ne
    sont jamais recalculés à partir de la définition actuelle d'une promotion.
    """

    if date_debut > date_fin:
        msg = "La date de debut doit preceder la date de fin."
        raise ValueError(
            msg,
        )

    fuseau = timezone.get_default_timezone()
    debut = timezone.make_aware(
        datetime.combine(date_debut, time.min),
        fuseau,
    )
    fin_exclusive = timezone.make_aware(
        datetime.combine(
            date_fin + timedelta(days=1),
            time.min,
        ),
        fuseau,
    )

    achats = Achat.objects.filter(
        promotion__isnull=False,
        type_achat=Achat.TypeAchat.PAYANT,
        date_achat__gte=debut,
        date_achat__lt=fin_exclusive,
        annulation__isnull=True,
    ).select_related(
        "promotion",
        "succursale",
    )

    if succursale is not None:
        achats = achats.filter(
            succursale=succursale,
        )

    achats_par_promotion = {}
    for achat in achats:
        if achat.promotion_id is None:
            continue

        promotion = achat.promotion
        ligne = achats_par_promotion.setdefault(
            promotion.pk,
            {
                "promotion": promotion,
                "nombre_achats": 0,
                "etampes_bonus_nettes": 0,
                "cafes_gratuits_estimes": Fraction(0, 1),
            },
        )

        ligne["nombre_achats"] += 1
        bonus = achat.etampes_bonus
        ligne["etampes_bonus_nettes"] += bonus

        if achat.seuil_fidelite_applique:
            ligne["cafes_gratuits_estimes"] += Fraction(
                bonus,
                achat.seuil_fidelite_applique,
            )

    lignes = sorted(
        achats_par_promotion.values(),
        key=lambda ligne: (
            ligne["promotion"].nom.lower(),
            ligne["promotion"].pk,
        ),
    )

    total_achats = sum(ligne["nombre_achats"] for ligne in lignes)
    total_bonus = sum(ligne["etampes_bonus_nettes"] for ligne in lignes)
    total_estime = sum(
        (ligne["cafes_gratuits_estimes"] for ligne in lignes),
        Fraction(0, 1),
    )

    return {
        "date_debut": date_debut,
        "date_fin": date_fin,
        "succursale": succursale,
        "lignes": lignes,
        "total_achats": total_achats,
        "total_bonus": total_bonus,
        "total_estime": total_estime,
    }
