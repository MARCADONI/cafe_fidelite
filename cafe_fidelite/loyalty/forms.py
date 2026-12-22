from zoneinfo import ZoneInfo

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Client
from .models import Promotion
from .models import Succursale
from .services_succursales import est_proprietaire
from .services_succursales import obtenir_succursales_autorisees


class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ("nom", "telephone", "courriel")


class RapportStatistiquesForm(forms.Form):
    date_debut = forms.DateField(
        label="Date de debut",
        widget=forms.DateInput(
            attrs={"type": "date"},
            format="%Y-%m-%d",
        ),
        input_formats=["%Y-%m-%d"],
    )

    date_fin = forms.DateField(
        label="Date de fin",
        widget=forms.DateInput(
            attrs={"type": "date"},
            format="%Y-%m-%d",
        ),
        input_formats=["%Y-%m-%d"],
    )

    succursale = forms.ModelChoiceField(
        queryset=Succursale.objects.none(),
        label="Succursale",
        required=False,
        empty_label="Toutes les succursales",
    )

    def __init__(
        self,
        *args,
        succursales=None,
        est_proprietaire=False,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        if succursales is not None:
            self.fields["succursale"].queryset = succursales.order_by("nom")

        # Le gerant ne choisit pas sa succursale

        if not est_proprietaire:
            self.fields.pop("succursale")

    def clean(self):

        donnees = super().clean()

        debut = donnees.get("date_debut")
        fin = donnees.get("date_fin")

        if debut and fin and debut > fin:
            msg = "La date de debut doit etre anterieure ou egale a la date de fin."
            raise forms.ValidationError(
                msg,
            )

        return donnees


class FusionClientForm(forms.Form):
    client_principal = forms.ModelChoiceField(
        queryset=Client.objects.none(),
        label="Client principal (a conserver)",
        empty_label="Selectionner le client principal",
    )

    client_secondaire = forms.ModelChoiceField(
        queryset=Client.objects.none(),
        label="Client secondaire (a fusionner)",
        empty_label="Selectionner le client secondaire",
    )

    confirmation = forms.BooleanField(
        label=("Je confirme vouloir fusionner ces deux comptes clients."),
        required=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        clients_actifs = Client.objects.filter(
            est_fusionne=False,
            est_anonymise=False,
        ).order_by("nom", "pk")

        self.fields["client_principal"].queryset = clients_actifs

        self.fields["client_secondaire"].queryset = clients_actifs

    def clean(self):
        cleaned_data = super().clean()

        principal = cleaned_data.get(
            "client_principal",
        )

        secondaire = cleaned_data.get(
            "client_secondaire",
        )

        if (
            principal is not None
            and secondaire is not None
            and principal.pk == secondaire.pk
        ):
            msg = "Vous devez selectionner deux clients differents."
            raise ValidationError(
                msg,
            )

        return cleaned_data


class AnonymisationClientForm(forms.Form):
    client = forms.ModelChoiceField(
        queryset=Client.objects.none(),
        label="Client a anonymiser",
        empty_label="Selectionner un client",
    )

    confirmation = forms.BooleanField(
        label="Je confirme l'anonymisation du client",
        required=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["client"].queryset = Client.objects.filter(
            est_anonymise=False,
            est_fusionne=False,
        ).order_by("nom", "pk")


class PromotionForm(forms.ModelForm):
    succursale = forms.ModelChoiceField(
        queryset=Succursale.objects.filter(active=True),
        required=False,
        label="Succursale",
        empty_label="Tout le réseau",
    )

    date_debut = forms.DateTimeField(
        label="Date de début",
        widget=forms.DateTimeInput(
            attrs={
                "type": "datetime-local",
                "class": "form-control",
            },
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    date_fin = forms.DateTimeField(
        label="Date de fin",
        required=False,
        widget=forms.DateTimeInput(
            attrs={
                "type": "datetime-local",
                "class": "form-control",
            },
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    class Meta:
        model = Promotion
        fields = (
            "nom",
            "type_promotion",
            "nombre_etampes",
            "date_debut",
            "date_fin",
            "jour_semaine",
            "succursale",
        )

    def __init__(
        self,
        *args,
        utilisateur=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.utilisateur = utilisateur

        if utilisateur is not None and not est_proprietaire(utilisateur):
            succursales = obtenir_succursales_autorisees(
                utilisateur,
            )
            self.fields["succursale"].queryset = succursales
            self.fields["succursale"].required = True
            self.fields["succursale"].empty_label = None

        if getattr(self.instance, "pk", None) is not None:
            self.fields.pop("date_debut", None)

        for name, field in self.fields.items():
            if name not in ("succursale",):
                field.widget.attrs.setdefault(
                    "class",
                    "form-control",
                )

    def _rendre_date_consciente(self, valeur):
        if valeur is None:
            return None
        if timezone.is_aware(valeur):
            return valeur
        return timezone.make_aware(
            valeur,
            ZoneInfo("America/Toronto"),
        )

    def clean(self):
        donnees = super().clean()

        debut = donnees.get("date_debut")
        fin = donnees.get("date_fin")
        type_promotion = donnees.get("type_promotion")
        jour = donnees.get("jour_semaine")

        if debut is not None:
            donnees["date_debut"] = self._rendre_date_consciente(debut)
        if fin is not None:
            donnees["date_fin"] = self._rendre_date_consciente(fin)

        if type_promotion == Promotion.TypePromotion.TEMPORAIRE:
            if fin is None:
                self.add_error(
                    "date_fin",
                    "Une promotion temporaire doit avoir une date de fin.",
                )
        elif type_promotion == Promotion.TypePromotion.RECURRENTE:
            if jour is None:
                self.add_error(
                    "jour_semaine",
                    "Une promotion récurrente doit avoir un jour de la semaine.",
                )

        if debut is not None and fin is not None:
            debut_conscient = donnees["date_debut"]
            fin_consciente = donnees["date_fin"]
            if fin_consciente < debut_conscient:
                self.add_error(
                    "date_fin",
                    "La date de fin doit suivre la date de début.",
                )

        return donnees


class AnnulationTransactionForm(forms.Form):
    TYPES_TRANSACTION = [
        ("payant", "Achat payant"),
        ("gratuit", "Cafe gratuit"),
        ("prepaye", "Cafe prepaye"),
        ("vente_carte", "Vente d'une carte prepayee"),
    ]

    type_transaction = forms.ChoiceField(
        choices=TYPES_TRANSACTION,
        label="Type de transaction",
    )

    transaction_id = forms.IntegerField(
        min_value=1,
        label="Identifiant de la transaction",
    )

    motif = forms.CharField(
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": ("Expliquez pourquoi la transaction doit etre annulee."),
            },
        ),
        label="Motif de l'annulation",
    )
