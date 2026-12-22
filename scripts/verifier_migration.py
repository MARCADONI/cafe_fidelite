from django.contrib.auth import get_user_model

from cafe_fidelite.loyalty.models import Achat
from cafe_fidelite.loyalty.models import AffectationSuccursale
from cafe_fidelite.loyalty.models import Annulation
from cafe_fidelite.loyalty.models import CartePrepayee
from cafe_fidelite.loyalty.models import Client
from cafe_fidelite.loyalty.models import EmissionCarte
from cafe_fidelite.loyalty.models import Fidelite
from cafe_fidelite.loyalty.models import FusionClient
from cafe_fidelite.loyalty.models import JournalAudit
from cafe_fidelite.loyalty.models import MouvementFidelite
from cafe_fidelite.loyalty.models import RegleFidelite
from cafe_fidelite.loyalty.models import Succursale


def verifier_migration():
    user_model = get_user_model()

    modeles = [
        user_model,
        Client,
        Fidelite,
        CartePrepayee,
        Achat,
        EmissionCarte,
        Annulation,
        MouvementFidelite,
        JournalAudit,
        RegleFidelite,
        Succursale,
        AffectationSuccursale,
        FusionClient,
    ]

    {
        "compteurs": {modele.__name__: modele.objects.count() for modele in modeles},
        "fidelite": list(
            Fidelite.objects.order_by("id").values(
                "id",
                "client_id",
                "client__nom",
                "progression",
                "recompenses",
                "dette_etampes",
            ),
        ),
        "cartes": list(
            CartePrepayee.objects.order_by("id").values(
                "id",
                "client_id",
                "cafes_restants",
                "active",
                "est_annulee",
                "est_cloturee",
            ),
        ),
        "achats": list(
            Achat.objects.order_by("id").values(
                "id",
                "client_id",
                "succursale__code",
                "type_achat",
                "carte_prepayee_id",
            ),
        ),
        "emissions": list(
            EmissionCarte.objects.order_by("id").values(
                "id",
                "carte_id",
                "succursale__code",
                "annulee",
            ),
        ),
        "annulations": list(
            Annulation.objects.order_by("id").values(
                "id",
                "achat_id",
                "emission_carte_id",
                "succursale__code",
            ),
        ),
        "succursales": list(
            Succursale.objects.order_by("id").values(
                "id",
                "code",
                "nom",
                "active",
            ),
        ),
    }


verifier_migration()
