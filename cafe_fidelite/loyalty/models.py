from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

NOMBRE_CAFES_CARTE_PREPAYEE = 11


class Promotion(models.Model):
    class TypePromotion(models.TextChoices):
        TEMPORAIRE = "TEMPORAIRE", "Temporaire"
        RECURRENTE = "RECURRENTE", "Récurrente"

    class JourSemaine(models.IntegerChoices):
        LUNDI = 0, "Lundi"
        MARDI = 1, "Mardi"
        MERCREDI = 2, "Mercredi"
        JEUDI = 3, "Jeudi"
        VENDREDI = 4, "Vendredi"
        SAMEDI = 5, "Samedi"
        DIMANCHE = 6, "Dimanche"

    nom = models.CharField(max_length=150)
    type_promotion = models.CharField(
        max_length=20,
        choices=TypePromotion.choices,
    )
    nombre_etampes = models.PositiveIntegerField(
        validators=[MinValueValidator(2)],
    )
    date_debut = models.DateTimeField()
    date_fin = models.DateTimeField(null=True, blank=True)
    jour_semaine = models.PositiveSmallIntegerField(
        choices=JourSemaine.choices,
        null=True,
        blank=True,
    )
    succursale = models.ForeignKey(
        "Succursale",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="promotions",
    )
    est_terminee = models.BooleanField(default=False)
    date_terminaison = models.DateTimeField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="promotions_creees",
    )

    class Meta:
        ordering = ["-nombre_etampes", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(nombre_etampes__gte=2),
                name="promotion_nombre_etampes_minimum",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        type_promotion="TEMPORAIRE",
                        date_fin__isnull=False,
                        jour_semaine__isnull=True,
                    )
                    | models.Q(
                        type_promotion="RECURRENTE",
                        jour_semaine__isnull=False,
                        date_fin__isnull=True,
                    )
                    | models.Q(
                        type_promotion="RECURRENTE",
                        jour_semaine__isnull=False,
                        date_fin__isnull=False,
                    )
                ),
                name="promotion_configuration_type",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(date_fin__isnull=True)
                    | models.Q(date_fin__gte=models.F("date_debut"))
                ),
                name="promotion_dates_valides",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(est_terminee=False)
                    | models.Q(date_terminaison__isnull=False)
                ),
                name="promotion_terminaison_date",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(jour_semaine__isnull=True)
                    | models.Q(jour_semaine__gte=0, jour_semaine__lte=6)
                ),
                name="promotion_jour_semaine_valide",
            ),
            models.CheckConstraint(
                condition=~models.Q(nom=""),
                name="promotion_nom_non_vide",
            ),
        ]

    def __str__(self):
        return self.nom

    def clean(self):
        super().clean()
        erreurs = {}
        self._valider_date_debut(erreurs)
        self._valider_type_promotion(erreurs)
        self._valider_dates(erreurs)
        self._valider_terminaison(erreurs)

        if erreurs:
            raise ValidationError(erreurs)

    def _valider_date_debut(self, erreurs):
        if timezone.is_naive(self.date_debut):
            erreurs["date_debut"] = "La date de début doit inclure un fuseau horaire."
            return

        fuseau = ZoneInfo("America/Toronto")
        debut_local = timezone.localtime(self.date_debut, fuseau)
        aujourd_hui = timezone.localdate(timezone.now(), fuseau)

        if self.pk is None and debut_local.date() < aujourd_hui:
            erreurs["date_debut"] = (
                "Une promotion ne peut pas être créée rétroactivement."
            )
        elif self.pk is not None:
            try:
                original = (
                    type(self)
                    .objects.only(
                        "date_debut",
                    )
                    .get(pk=self.pk)
                )
            except type(self).DoesNotExist:
                return

            if original.date_debut != self.date_debut:
                erreurs["date_debut"] = (
                    "La date de début d'une promotion existante "
                    "ne peut pas être modifiée."
                )

    def _valider_type_promotion(self, erreurs):
        if self.type_promotion == self.TypePromotion.TEMPORAIRE:
            if self.date_fin is None:
                erreurs["date_fin"] = (
                    "Une promotion temporaire doit avoir une date de fin."
                )
            if self.jour_semaine is not None:
                erreurs["jour_semaine"] = (
                    "Une promotion temporaire ne peut pas avoir de jour récurrent."
                )
        elif self.type_promotion == self.TypePromotion.RECURRENTE:
            if self.jour_semaine is None:
                erreurs["jour_semaine"] = (
                    "Une promotion récurrente doit avoir un jour de la semaine."
                )
        else:
            erreurs["type_promotion"] = "Type de promotion invalide."

    def _valider_dates(self, erreurs):
        if (
            self.date_fin is not None
            and timezone.is_aware(self.date_fin)
            and timezone.is_aware(self.date_debut)
            and self.date_fin < self.date_debut
        ):
            erreurs["date_fin"] = "La date de fin doit suivre la date de début."

        if self.date_fin is not None and timezone.is_aware(self.date_fin):
            fuseau = ZoneInfo("America/Toronto")
            fin_locale = timezone.localtime(self.date_fin, fuseau)
            aujourd_hui = timezone.localdate(timezone.now(), fuseau)
            if fin_locale.date() < aujourd_hui:
                erreurs["date_fin"] = (
                    "Une promotion ne peut pas être modifiée ou créée "
                    "avec une date de fin rétroactive."
                )
        elif self.date_fin is not None:
            erreurs["date_fin"] = "La date de fin doit inclure un fuseau horaire."

    def _valider_terminaison(self, erreurs):
        if not self.est_terminee:
            return

        if self.date_terminaison is None:
            erreurs["date_terminaison"] = (
                "Une promotion terminée doit avoir une date de terminaison."
            )
        elif timezone.is_naive(self.date_terminaison):
            erreurs["date_terminaison"] = (
                "La date de terminaison doit inclure un fuseau horaire."
            )

    def terminer(self, date_terminaison=None):
        if date_terminaison is None:
            date_terminaison = timezone.now()
        if timezone.is_naive(date_terminaison):
            msg = "La date de terminaison doit inclure un fuseau horaire."
            raise ValidationError(
                msg,
            )
        self.est_terminee = True
        self.date_terminaison = date_terminaison


class Succursale(models.Model):
    """
    Represente une succursale du reseau Cafe Fidelite.
    """

    nom = models.CharField(
        max_length=150,
    )

    code = models.CharField(
        max_length=20,
        unique=True,
    )

    adresse = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    active = models.BooleanField(
        default=True,
    )

    date_creation = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["nom"]
        verbose_name = "Succursale"
        verbose_name_plural = "Succursales"

    def __str__(self):
        return f"{self.nom} ({self.code})"


class AffectationSuccursale(models.Model):
    """
    Association entre un employe et une succursale.
    """

    employe = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="affectations_succursales",
    )

    succursale = models.ForeignKey(
        Succursale,
        on_delete=models.PROTECT,
        related_name="affectations_employes",
    )

    active = models.BooleanField(
        default=True,
    )

    date_affectation = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["employe", "succursale"],
                name="affectation_employe_succursale_unique",
            ),
        ]

        verbose_name = "Affectation succursale"
        verbose_name_plural = "Affectations succursales"

    def __str__(self):
        return f"{self.employe.username} - {self.succursale.nom}"


class Client(models.Model):
    nom = models.CharField(
        max_length=150,
        blank=True,
        default="",
    )

    telephone = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
    )

    courriel = models.EmailField(
        blank=True,
        default="",
    )

    date_creation = models.DateTimeField(
        auto_now_add=True,
    )

    est_anonymise = models.BooleanField(
        default=False,
    )

    date_anonymisation = models.DateTimeField(
        null=True,
        blank=True,
    )

    est_fusionne = models.BooleanField(
        default=False,
    )

    fusionne_vers = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="anciens_doublons",
    )

    def __str__(self):
        if self.est_anonymise:
            return f"Client anonymise #{self.id}"

        if self.est_fusionne:
            return f"Client fusionne #{self.id}"

        return self.nom


class Fidelite(models.Model):
    client = models.OneToOneField(
        Client,
        on_delete=models.CASCADE,
        related_name="fidelite",
    )

    progression = models.PositiveIntegerField(
        default=0,
    )

    recompenses = models.PositiveIntegerField(
        default=0,
    )

    dette_etampes = models.PositiveIntegerField(
        default=0,
    )

    def __str__(self):
        return (
            f"Fidelite du client #{self.client_id} - "
            f"{self.progression} etampes, "
            f"{self.recompenses} recompenses, "
            f"{self.dette_etampes} etampes de dette"
        )


class CartePrepayee(models.Model):
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="cartes_prepayees",
    )
    cafes_restants = models.PositiveIntegerField(
        default=NOMBRE_CAFES_CARTE_PREPAYEE,
    )
    date_emission = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)

    est_annulee = models.BooleanField(
        default=False,
    )

    est_cloturee = models.BooleanField(
        default=False,
    )

    def __str__(self):
        return f"Carte de {self.client.nom} - {self.cafes_restants} cafes restants"


class Achat(models.Model):
    class TypeAchat(models.TextChoices):
        PAYANT = "PAYANT", "Payant"
        GRATUIT_FIDELITE = "GRATUIT_FIDELITE", "Gratuit - fidelite"
        PREPAYE = "PREPAYE", "Prepayé"

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="achats",
    )
    succursale = models.ForeignKey(
        Succursale,
        on_delete=models.PROTECT,
        related_name="achats",
    )
    type_achat = models.CharField(
        max_length=20,
        choices=TypeAchat.choices,
        default=TypeAchat.PAYANT,
    )
    carte_prepayee = models.ForeignKey(
        CartePrepayee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="achats",
    )
    date_achat = models.DateTimeField(auto_now_add=True)

    employe = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="achats_enregistres",
    )

    seuil_fidelite_applique = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    etampes_ajoutees = models.PositiveIntegerField(
        default=0,
    )

    dette_remboursee = models.PositiveIntegerField(
        default=0,
    )

    recompenses_generees = models.PositiveIntegerField(
        default=0,
    )

    effets_traces = models.BooleanField(
        default=False,
    )

    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="achats",
    )

    etampes_bonus = models.PositiveIntegerField(default=0)

    etampes_total_attribuees = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.client.nom} - {self.get_type_achat_display()}"


class RegleFidelite(models.Model):
    seuil = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )

    date_entree_vigueur = models.DateTimeField(
        unique=True,
    )

    date_creation = models.DateTimeField(
        auto_now_add=True,
    )

    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="regles_fidelite_creees",
    )

    class Meta:
        ordering = ["date_entree_vigueur"]

    def __str__(self):
        return f"{self.seuil} etampes a partir du {self.date_entree_vigueur}"


class EmissionCarte(models.Model):
    carte = models.OneToOneField(
        "CartePrepayee",
        on_delete=models.PROTECT,
        related_name="emission",
    )

    succursale = models.ForeignKey(
        Succursale,
        on_delete=models.PROTECT,
        related_name="emissions_cartes",
    )

    employe = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="emissions_cartes",
    )

    date_emission = models.DateTimeField()

    annulee = models.BooleanField(
        default=False,
    )

    def __str__(self):
        return f"Emission de la carte #{self.carte_id}"


class Annulation(models.Model):
    achat = models.OneToOneField(
        "Achat",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="annulation",
    )

    emission_carte = models.OneToOneField(
        "EmissionCarte",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="annulation",
    )

    succursale = models.ForeignKey(
        Succursale,
        on_delete=models.PROTECT,
        related_name="annulations",
    )

    gerant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="annulations_effectuees",
    )

    motif = models.TextField()

    date_annulation = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(achat__isnull=False)
                        & models.Q(emission_carte__isnull=True)
                    )
                    | (
                        models.Q(achat__isnull=True)
                        & models.Q(emission_carte__isnull=False)
                    )
                ),
                name="annulation_une_seule_cible",
            ),
        ]

    def __str__(self):
        return f"Annulation #{self.pk}"


class FusionClient(models.Model):
    client_principal = models.ForeignKey(
        "Client",
        on_delete=models.PROTECT,
        related_name="fusions_recues",
    )

    client_secondaire = models.ForeignKey(
        "Client",
        on_delete=models.PROTECT,
        related_name="fusions_sources",
    )

    gerant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fusions_effectuees",
    )

    date_fusion = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(
                    client_principal=models.F(
                        "client_secondaire",
                    ),
                ),
                name="fusion_clients_distincts",
            ),
        ]

    def __str__(self):
        return (
            f"Fusion du client #{self.client_secondaire_id} "
            f"vers le client #{self.client_principal_id}"
        )


class MouvementFidelite(models.Model):
    class TypeMouvement(models.TextChoices):
        ACHAT = "ACHAT", "Achat payant"
        CONVERSION = "CONVERSION", "Conversion en recompense"
        UTILISATION = "UTILISATION", "Utilisation recompense"
        ANNULATION = "ANNULATION", "Correction d'annulation"
        FUSION = "FUSION", "Fusion de clients"

    client = models.ForeignKey(
        "Client",
        on_delete=models.PROTECT,
        related_name="mouvements_fidelite",
    )

    achat = models.ForeignKey(
        "Achat",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mouvements_fidelite",
    )

    annulation = models.ForeignKey(
        "Annulation",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mouvements_fidelite",
    )

    type_mouvement = models.CharField(
        max_length=20,
        choices=TypeMouvement.choices,
    )

    variation_etampes = models.IntegerField(default=0)

    variation_recompenses = models.IntegerField(default=0)

    variation_dette = models.IntegerField(default=0)

    date_mouvement = models.DateTimeField(
        auto_now_add=True,
    )

    commentaire = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    def __str__(self):
        return f"Mouvement #{self.pk} - {self.type_mouvement}"


class JournalAudit(models.Model):
    class TypeAction(models.TextChoices):
        FUSION = "FUSION", "Fusion de clients"
        ANONYMISATION = "ANONYMISATION", "Anonymisation"
        ANNULATION_ACHAT = "ANNULATION_ACHAT", "Annulation d'achat"
        ANNULATION_RECOMPENSE = (
            "ANNULATION_RECOMPENSE",
            "Annulation de recompense",
        )
        ANNULATION_CARTE = (
            "ANNULATION_CARTE",
            "Annulation de carte",
        )
        REGLE_FIDELITE = (
            "REGLE_FIDELITE",
            "Modification de regle",
        )

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    succursale = models.ForeignKey(
        Succursale,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="journaux_audit",
    )

    action = models.CharField(
        max_length=30,
        choices=TypeAction.choices,
    )

    objet_id = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    description = models.TextField(
        blank=True,
    )

    date_action = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-date_action"]

    def __str__(self):
        return f"{self.get_action_display()} - {self.date_action}"
