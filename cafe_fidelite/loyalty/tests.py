# =====================================================
# IMPORTS PYTHON
# =====================================================
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from datetime import time
from datetime import timedelta
from fractions import Fraction
from http import HTTPStatus
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.db import IntegrityError
from django.db import close_old_connections
from django.db import connection
from django.db import transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import Client as DjangoClient
from django.test import RequestFactory

# =====================================================
# IMPORTS DJANGO
# =====================================================
from django.test import TestCase
from django.test import TransactionTestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import get_random_string

from cafe_fidelite.loyalty.admin import AffectationSuccursaleAdminForm
from cafe_fidelite.loyalty.models import NOMBRE_CAFES_CARTE_PREPAYEE
from cafe_fidelite.loyalty.models import Achat
from cafe_fidelite.loyalty.models import AffectationSuccursale
from cafe_fidelite.loyalty.models import Annulation
from cafe_fidelite.loyalty.models import CartePrepayee

# =====================================================
# MODELES DE L'APPLICATION
# =====================================================
from cafe_fidelite.loyalty.models import Client
from cafe_fidelite.loyalty.models import EmissionCarte
from cafe_fidelite.loyalty.models import Fidelite
from cafe_fidelite.loyalty.models import FusionClient
from cafe_fidelite.loyalty.models import JournalAudit
from cafe_fidelite.loyalty.models import MouvementFidelite
from cafe_fidelite.loyalty.models import Promotion
from cafe_fidelite.loyalty.models import RegleFidelite
from cafe_fidelite.loyalty.models import Succursale

# =====================================================
# RAPPORTS STATISTIQUES
# =====================================================
from cafe_fidelite.loyalty.rapports import generer_rapport
from cafe_fidelite.loyalty.rapports import generer_rapport_promotions
from cafe_fidelite.loyalty.services import annuler_achat_payant
from cafe_fidelite.loyalty.services import annuler_utilisation_carte
from cafe_fidelite.loyalty.services import annuler_utilisation_recompense
from cafe_fidelite.loyalty.services import annuler_vente_carte
from cafe_fidelite.loyalty.services import anonymiser_client
from cafe_fidelite.loyalty.services import emettre_carte_prepayee
from cafe_fidelite.loyalty.services import enregistrer_achat_payant
from cafe_fidelite.loyalty.services import fusionner_clients

# =====================================================
# SERVICES DE L'APPLICATION
# =====================================================
from cafe_fidelite.loyalty.services import obtenir_regle_fidelite
from cafe_fidelite.loyalty.services import programmer_regle_fidelite
from cafe_fidelite.loyalty.services import utiliser_carte_prepayee
from cafe_fidelite.loyalty.services import utiliser_recompense
from cafe_fidelite.loyalty.services import verifier_client_actif
from cafe_fidelite.loyalty.services_promotions import creer_promotion
from cafe_fidelite.loyalty.services_promotions import modifier_promotion
from cafe_fidelite.loyalty.services_promotions import obtenir_nombre_etampes_pour_achat
from cafe_fidelite.loyalty.services_promotions import obtenir_promotion_applicable
from cafe_fidelite.loyalty.services_promotions import terminer_promotion
from cafe_fidelite.loyalty.services_succursales import obtenir_succursale_active
from cafe_fidelite.loyalty.services_succursales import obtenir_succursales_autorisees
from cafe_fidelite.loyalty.services_succursales import verifier_acces_succursale
from config.urls import healthcheck

MOT_DE_PASSE_TEST = get_random_string(length=32)
SEUIL_FIDELITE_STANDARD = 10
SEUIL_FIDELITE_PLANIFIE = 12
NOMBRE_CAFES_APRES_CONSOMMATION = NOMBRE_CAFES_CARTE_PREPAYEE - 1


def creer_employe_v3(username, role, *succursales, staff=False):
    utilisateur = get_user_model().objects.create_user(
        username=username,
        is_staff=staff,
    )
    groupe, _ = Group.objects.get_or_create(name=role)
    utilisateur.groups.add(groupe)
    for succursale in succursales:
        AffectationSuccursale.objects.create(employe=utilisateur, succursale=succursale)
    return utilisateur


def preparer_contexte_v3(test):
    test.succursale_v3, _ = Succursale.objects.get_or_create(
        code="TESTV3A",
        defaults={"nom": "Cafe test A", "active": True},
    )
    for attr, role in (
        ("gerant", "Gerant"),
        ("barista", "Barista"),
        ("employe", "Barista"),
    ):
        utilisateur = getattr(test, attr, None)
        if utilisateur is not None:
            groupe, _ = Group.objects.get_or_create(name=role)
            utilisateur.groups.add(groupe)
            AffectationSuccursale.objects.get_or_create(
                employe=utilisateur,
                succursale=test.succursale_v3,
            )
    test.proprietaire = creer_employe_v3("owner_fixture_v3", "Proprietaire", staff=True)
    test.barista_v3 = creer_employe_v3(
        "barista_fixture_v3",
        "Barista",
        test.succursale_v3,
    )
    if not RegleFidelite.objects.filter(
        date_entree_vigueur__lte=timezone.now(),
    ).exists():
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=timezone.now() - timedelta(days=1),
        )


class RegleFideliteTests(TestCase):
    def setUp(self):
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=(timezone.now() - timedelta(days=30)),
        )
        preparer_contexte_v3(self)

    def test_regle_actuelle(self):
        regle = obtenir_regle_fidelite()
        assert regle.seuil == SEUIL_FIDELITE_STANDARD

    def test_regle_future_non_appliquee(self):
        RegleFidelite.objects.create(
            seuil=12,
            date_entree_vigueur=(timezone.now() + timedelta(days=10)),
        )
        regle = obtenir_regle_fidelite()
        assert regle.seuil == SEUIL_FIDELITE_STANDARD

    def test_regle_future_apres_entree_en_vigueur(self):
        date_future = timezone.now() + timedelta(days=10)
        RegleFidelite.objects.create(
            seuil=SEUIL_FIDELITE_PLANIFIE,
            date_entree_vigueur=date_future,
        )
        regle = obtenir_regle_fidelite(
            date_future + timedelta(minutes=1),
        )
        assert regle.seuil == SEUIL_FIDELITE_PLANIFIE


class AnnulationAchatPayantTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant = user_model.objects.create_user(
            username="gerant_test",
            password=MOT_DE_PASSE_TEST,
        )
        self.gerant.groups.add(groupe_gerant)
        self.client = Client.objects.create(
            nom="Client Test",
            telephone="5551234567",
        )
        self.fidelite = Fidelite.objects.create(
            client=self.client,
            progression=5,
            recompenses=0,
        )
        preparer_contexte_v3(self)

    def test_annulation_achat_simple(self):
        achat = enregistrer_achat_payant(
            self.client,
            employe=self.gerant,
        )
        self.fidelite.refresh_from_db()
        progression_apres_achat = 6
        assert self.fidelite.progression == progression_apres_achat
        annuler_achat_payant(
            achat.id,
            self.gerant,
            "Erreur de saisie",
        )
        self.fidelite.refresh_from_db()
        progression_apres_annulation = 5
        assert self.fidelite.progression == progression_apres_annulation
        assert Annulation.objects.filter(achat=achat).exists()

    def test_annulation_avec_recompense_disponible(self):
        self.fidelite.progression = 9
        self.fidelite.recompenses = 0
        self.fidelite.save()
        achat = enregistrer_achat_payant(
            self.client,
            employe=self.gerant,
        )
        self.fidelite.refresh_from_db()
        assert self.fidelite.progression == 0
        assert self.fidelite.recompenses == 1
        annuler_achat_payant(
            achat.id,
            self.gerant,
            "Achat enregistre par erreur",
        )
        self.fidelite.refresh_from_db()
        progression_restituee = 9
        assert self.fidelite.progression == progression_restituee
        assert self.fidelite.recompenses == 0
        assert self.fidelite.dette_etampes == 0

    def test_mouvements_achat_avec_recompense(self):
        self.fidelite.progression = 9
        self.fidelite.recompenses = 0
        self.fidelite.dette_etampes = 0
        self.fidelite.save()
        achat = enregistrer_achat_payant(
            self.client,
            employe=self.gerant,
        )
        mouvements = list(
            achat.mouvements_fidelite.order_by("id"),
        )
        nombre_mouvements_attendu = 2
        assert len(mouvements) == nombre_mouvements_attendu
        total_etampes = sum(mouvement.variation_etampes for mouvement in mouvements)
        total_recompenses = sum(
            mouvement.variation_recompenses for mouvement in mouvements
        )
        variation_etampes_attendue = 1 - SEUIL_FIDELITE_STANDARD
        assert total_etampes == variation_etampes_attendue
        assert total_recompenses == 1
        self.fidelite.refresh_from_db()
        assert self.fidelite.progression == 0
        assert self.fidelite.recompenses == 1

    def test_annulation_cree_mouvement_compensatoire(self):
        self.fidelite.progression = 5
        self.fidelite.recompenses = 0
        self.fidelite.dette_etampes = 0
        self.fidelite.save()
        achat = enregistrer_achat_payant(
            self.client,
            employe=self.gerant,
        )
        annulation = annuler_achat_payant(
            achat.id,
            self.gerant,
            "Erreur de saisie",
        )
        mouvement = MouvementFidelite.objects.get(
            annulation=annulation,
        )
        assert mouvement.variation_etampes == -1
        assert mouvement.variation_dette == 0
        self.fidelite.refresh_from_db()
        progression_restante = 5
        assert self.fidelite.progression == progression_restante

    def test_impossible_annuler_deux_fois(self):
        achat = enregistrer_achat_payant(
            self.client,
            employe=self.gerant,
        )
        annuler_achat_payant(
            achat.id,
            self.gerant,
            "Premiere annulation",
        )
        with pytest.raises(ValueError, match="deja ete annule"):
            annuler_achat_payant(
                achat.id,
                self.gerant,
                "Deuxieme annulation",
            )


class UtilisationRecompenseTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant = user_model.objects.create_user(
            username="gerant_recompense_test",
            password=MOT_DE_PASSE_TEST,
        )
        self.gerant.groups.add(groupe_gerant)
        self.client = Client.objects.create(
            nom="Client Recompense",
            telephone="5559876543",
        )
        self.fidelite = Fidelite.objects.create(
            client=self.client,
            progression=0,
            recompenses=2,
        )
        preparer_contexte_v3(self)

    def test_utilisation_recompense(self):
        achat = utiliser_recompense(
            self.client,
            employe=self.gerant,
        )
        self.fidelite.refresh_from_db()
        assert self.fidelite.recompenses == 1
        assert achat.type_achat == Achat.TypeAchat.GRATUIT_FIDELITE
        mouvement = MouvementFidelite.objects.get(
            achat=achat,
            type_mouvement=(MouvementFidelite.TypeMouvement.UTILISATION),
        )
        assert mouvement.variation_recompenses == -1

    def test_annulation_restitue_recompense(self):
        achat = utiliser_recompense(
            self.client,
            employe=self.gerant,
        )
        annulation = annuler_utilisation_recompense(
            achat.id,
            self.gerant,
            "Erreur de saisie",
        )
        self.fidelite.refresh_from_db()
        recompenses_attendues = 2
        assert self.fidelite.recompenses == recompenses_attendues
        assert Annulation.objects.filter(pk=annulation.pk, achat=achat).exists()
        mouvement = MouvementFidelite.objects.get(
            annulation=annulation,
        )
        assert mouvement.variation_recompenses == 1

    def test_impossible_utiliser_sans_recompense(self):
        self.fidelite.recompenses = 0
        self.fidelite.save()
        with pytest.raises(ValueError, match="aucune recompense"):
            utiliser_recompense(
                self.client,
                employe=self.gerant,
            )

    def test_impossible_annuler_deux_fois(self):
        achat = utiliser_recompense(
            self.client,
            employe=self.gerant,
        )
        annuler_utilisation_recompense(
            achat.id,
            self.gerant,
            "Premiere annulation",
        )
        with pytest.raises(ValueError, match="deja ete annulee"):
            annuler_utilisation_recompense(
                achat.id,
                self.gerant,
                "Deuxieme annulation",
            )
        self.fidelite.refresh_from_db()
        recompenses_attendues = 2
        assert self.fidelite.recompenses == recompenses_attendues


class CartePrepayeeTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant = user_model.objects.create_user(
            username="gerant_carte_test",
            password=MOT_DE_PASSE_TEST,
        )
        self.gerant.groups.add(groupe_gerant)
        self.client = Client.objects.create(
            nom="Client Carte",
            telephone="5552223333",
        )
        preparer_contexte_v3(self)

    def test_emission_carte(self):
        carte = emettre_carte_prepayee(
            self.client,
            employe=self.gerant,
        )
        assert carte.cafes_restants == NOMBRE_CAFES_CARTE_PREPAYEE
        assert EmissionCarte.objects.filter(carte=carte).exists()

    def test_utilisation_carte(self):
        carte = emettre_carte_prepayee(
            self.client,
            employe=self.gerant,
        )
        achat = utiliser_carte_prepayee(
            carte,
            employe=self.gerant,
        )
        carte.refresh_from_db()
        assert carte.cafes_restants == NOMBRE_CAFES_APRES_CONSOMMATION
        assert achat.type_achat == Achat.TypeAchat.PREPAYE

    def test_annulation_utilisation(self):
        carte = emettre_carte_prepayee(
            self.client,
            employe=self.gerant,
        )
        achat = utiliser_carte_prepayee(
            carte,
            employe=self.gerant,
        )
        annulation = annuler_utilisation_carte(
            achat.id,
            self.gerant,
            "Erreur de saisie",
        )
        carte.refresh_from_db()
        assert carte.cafes_restants == NOMBRE_CAFES_CARTE_PREPAYEE
        assert Annulation.objects.filter(pk=annulation.pk).exists()

    def test_annulation_vente_carte(self):
        carte = emettre_carte_prepayee(
            self.client,
            employe=self.gerant,
        )
        annuler_vente_carte(
            carte.emission.id,
            self.gerant,
            "Vente enregistree par erreur",
        )
        carte.refresh_from_db()
        assert carte.est_annulee
        assert not carte.active

    def test_impossible_annuler_vente_utilisee(self):
        carte = emettre_carte_prepayee(
            self.client,
            employe=self.gerant,
        )
        utiliser_carte_prepayee(
            carte,
            employe=self.gerant,
        )
        with pytest.raises(ValueError, match="historique de consommation"):
            annuler_vente_carte(
                carte.emission.id,
                self.gerant,
                "Annulation impossible",
            )


class RapportStatistiquesTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        groupe, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant = user_model.objects.create_user(
            username="gerant_rapport",
            password=MOT_DE_PASSE_TEST,
        )
        self.gerant.groups.add(groupe)
        self.barista = user_model.objects.create_user(
            username="barista_rapport",
            password=MOT_DE_PASSE_TEST,
        )
        self.client_cafe = Client.objects.create(
            nom="Client Rapport",
            telephone="5551112222",
        )
        preparer_contexte_v3(self)

    def test_rapport_exclut_achat_annule(self):
        Achat.objects.create(
            client=self.client_cafe,
            type_achat=Achat.TypeAchat.PAYANT,
            succursale=self.succursale_v3,
        )
        achat_annule = Achat.objects.create(
            client=self.client_cafe,
            type_achat=Achat.TypeAchat.PAYANT,
            succursale=self.succursale_v3,
        )
        Annulation.objects.create(
            achat=achat_annule,
            gerant=self.gerant,
            motif="Erreur",
            succursale=self.succursale_v3,
        )
        aujourd_hui = timezone.localdate()
        rapport = generer_rapport(
            aujourd_hui,
            aujourd_hui,
        )
        assert rapport["cafes_payants"] == 1

    def test_rapport_compte_cartes(self):
        carte = CartePrepayee.objects.create(
            client=self.client_cafe,
            cafes_restants=11,
        )
        EmissionCarte.objects.create(
            carte=carte,
            employe=self.gerant,
            date_emission=timezone.now(),
            succursale=self.succursale_v3,
        )
        aujourd_hui = timezone.localdate()
        rapport = generer_rapport(
            aujourd_hui,
            aujourd_hui,
        )
        assert rapport["cartes_vendues"] == 1

    def test_barista_ne_peut_pas_voir_rapport(self):
        self.client.force_login(self.barista)
        reponse = self.client.get(
            reverse("loyalty:rapport_statistiques"),
        )
        assert reponse.status_code == HTTPStatus.FORBIDDEN

    def test_gerant_peut_voir_rapport(self):
        self.client.force_login(self.gerant)
        reponse = self.client.get(
            reverse("loyalty:rapport_statistiques"),
            {
                "date_debut": "2026-10-01",
                "date_fin": "2026-10-18",
            },
        )
        assert reponse.status_code == HTTPStatus.OK
        assert "rapport" in reponse.context


class FusionClientTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_fusion",
            password=MOT_DE_PASSE_TEST,
        )
        self.employe = user_model.objects.create_user(
            username="employe_fusion",
            password=MOT_DE_PASSE_TEST,
        )
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe_gerant)
        self.principal = Client.objects.create(
            nom="Alice",
            telephone="1111111111",
            courriel="alice@example.com",
        )
        self.secondaire = Client.objects.create(
            nom="Alice Dupont",
            telephone="2222222222",
            courriel="alice2@example.com",
        )
        self.fidelite_principale = Fidelite.objects.get_or_create(
            client=self.principal,
        )[0]
        self.fidelite_secondaire = Fidelite.objects.get_or_create(
            client=self.secondaire,
        )[0]
        self.fidelite_principale.progression = 7
        self.fidelite_principale.recompenses = 1
        self.fidelite_principale.dette_etampes = 0
        self.fidelite_principale.save()
        self.fidelite_secondaire.progression = 2
        self.fidelite_secondaire.recompenses = 2
        self.fidelite_secondaire.dette_etampes = 1
        self.fidelite_secondaire.save()
        preparer_contexte_v3(self)

    def test_fusion_additionne_les_soldes(self):
        fusion = fusionner_clients(
            self.principal.id,
            self.secondaire.id,
            self.proprietaire,
        )
        self.fidelite_principale.refresh_from_db()
        self.fidelite_secondaire.refresh_from_db()
        self.secondaire.refresh_from_db()
        progression_fusionnee_attendue = 7 + 2
        recompenses_fusionnees_attendues = 1 + 2
        assert self.fidelite_principale.progression == progression_fusionnee_attendue
        assert self.fidelite_principale.recompenses == recompenses_fusionnees_attendues
        assert self.fidelite_principale.dette_etampes == 1
        assert self.fidelite_secondaire.progression == 0
        assert self.fidelite_secondaire.recompenses == 0
        assert self.secondaire.est_fusionne
        assert self.secondaire.fusionne_vers == self.principal
        assert fusion.gerant == self.proprietaire

    def test_fusion_transfere_les_cartes(self):
        carte = CartePrepayee.objects.create(
            client=self.secondaire,
            cafes_restants=8,
            active=True,
        )
        fusionner_clients(
            self.principal.id,
            self.secondaire.id,
            self.proprietaire,
        )
        carte.refresh_from_db()
        assert carte.client == self.principal
        cafes_transferts_attendus = 8
        assert carte.cafes_restants == cafes_transferts_attendus

    def test_impossible_fusionner_avec_soi_meme(self):
        with pytest.raises(ValueError, match="lui-meme"):
            fusionner_clients(
                self.principal.id,
                self.principal.id,
                self.proprietaire,
            )
        assert FusionClient.objects.count() == 0

    def test_impossible_fusionner_deux_fois(self):
        fusionner_clients(
            self.principal.id,
            self.secondaire.id,
            self.proprietaire,
        )
        with pytest.raises(ValueError, match="deja fusionne"):
            fusionner_clients(
                self.principal.id,
                self.secondaire.id,
                self.proprietaire,
            )
        assert FusionClient.objects.count() == 1

    def test_employe_ne_peut_pas_fusionner(self):
        with pytest.raises(PermissionDenied):
            fusionner_clients(
                self.principal.id,
                self.secondaire.id,
                self.employe,
            )
        self.fidelite_principale.refresh_from_db()
        progression_initiale = 7
        assert self.fidelite_principale.progression == progression_initiale
        assert FusionClient.objects.count() == 0

    def test_fusion_conserve_historique_achats(self):
        achat = Achat.objects.create(
            client=self.secondaire,
            type_achat=Achat.TypeAchat.PAYANT,
            succursale=self.succursale_v3,
        )
        fusionner_clients(
            self.principal.id,
            self.secondaire.id,
            self.proprietaire,
        )
        achat.refresh_from_db()
        assert achat.client == self.secondaire
        assert Achat.objects.filter(pk=achat.pk).exists()

    def test_fusion_cree_mouvements_compensatoires(self):
        fusionner_clients(
            self.principal.id,
            self.secondaire.id,
            self.proprietaire,
        )
        mouvements = MouvementFidelite.objects.filter(
            type_mouvement=(MouvementFidelite.TypeMouvement.FUSION),
        )
        nombre_mouvements_attendu = 2
        assert mouvements.count() == nombre_mouvements_attendu
        assert sum(m.variation_etampes for m in mouvements) == 0
        assert sum(m.variation_recompenses for m in mouvements) == 0
        assert sum(m.variation_dette for m in mouvements) == 0

    def test_compte_fusionne_refuse_nouvel_achat(self):
        fusionner_clients(
            self.principal.id,
            self.secondaire.id,
            self.proprietaire,
        )
        self.secondaire.refresh_from_db()
        with pytest.raises(ValueError, match="fusionne"):
            enregistrer_achat_payant(
                self.secondaire,
                employe=self.barista_v3,
            )


class FusionClientInterfaceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_interface",
            password=MOT_DE_PASSE_TEST,
        )
        self.barista = user_model.objects.create_user(
            username="barista_interface",
            password=MOT_DE_PASSE_TEST,
        )
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe_gerant)
        self.principal = Client.objects.create(
            nom="Alice",
            telephone="3333333333",
        )
        self.secondaire = Client.objects.create(
            nom="Alice Dupont",
            telephone="4444444444",
        )
        Fidelite.objects.get_or_create(
            client=self.principal,
        )
        Fidelite.objects.get_or_create(
            client=self.secondaire,
        )
        self.url = reverse(
            "loyalty:fusion_clients",
        )
        preparer_contexte_v3(self)

    def test_proprietaire_peut_ouvrir_page(self):
        self.client.force_login(self.proprietaire)
        reponse = self.client.get(self.url)
        assert reponse.status_code == HTTPStatus.OK

    def test_barista_ne_peut_pas_ouvrir_page(self):
        self.client.force_login(self.barista)
        reponse = self.client.get(self.url)
        assert reponse.status_code == HTTPStatus.FORBIDDEN

    def test_utilisateur_non_connecte_est_redirige(self):
        reponse = self.client.get(self.url)
        assert reponse.status_code == HTTPStatus.FOUND

    def test_proprietaire_peut_fusionner_clients(self):
        self.client.force_login(self.proprietaire)
        reponse = self.client.post(
            self.url,
            {
                "client_principal": self.principal.pk,
                "client_secondaire": self.secondaire.pk,
                "confirmation": "on",
            },
        )
        assert reponse.status_code == HTTPStatus.FOUND
        self.secondaire.refresh_from_db()
        assert self.secondaire.est_fusionne
        assert self.secondaire.fusionne_vers_id == self.principal.pk
        assert FusionClient.objects.count() == 1

    def test_formulaire_refuse_meme_client(self):
        self.client.force_login(self.proprietaire)
        reponse = self.client.post(
            self.url,
            {
                "client_principal": self.principal.pk,
                "client_secondaire": self.principal.pk,
                "confirmation": "on",
            },
        )
        assert reponse.status_code == HTTPStatus.OK
        assert FusionClient.objects.count() == 0
        assert reponse.context["form"].errors


class AnonymisationClientTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        # Creer un gerant
        self.gerant = user_model.objects.create_user(
            username="gerant_anonymisation",
            password=MOT_DE_PASSE_TEST,
        )
        # Creer un barista
        self.barista = user_model.objects.create_user(
            username="barista_anonymisation",
            password=MOT_DE_PASSE_TEST,
        )
        # Attribuer le role de gerant
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe_gerant)
        # Creer un client
        self.client_test = Client.objects.create(
            nom="Alice Dupont",
            telephone="5551234567",
            courriel="alice@example.com",
        )
        # Creer son compte de fidelite
        Fidelite.objects.get_or_create(
            client=self.client_test,
        )
        preparer_contexte_v3(self)

    def test_anonymisation_efface_donnees_personnelles(self):
        anonymiser_client(
            self.client_test.pk,
            self.proprietaire,
        )
        self.client_test.refresh_from_db()
        assert self.client_test.nom == "Client anonymise"
        assert self.client_test.telephone is None
        assert self.client_test.courriel == ""
        assert self.client_test.est_anonymise
        assert self.client_test.date_anonymisation is not None

    def test_anonymisation_conserve_achats(self):
        achat = Achat.objects.create(
            client=self.client_test,
            type_achat=Achat.TypeAchat.PAYANT,
            succursale=self.succursale_v3,
        )
        anonymiser_client(
            self.client_test.pk,
            self.proprietaire,
        )
        achat.refresh_from_db()
        assert achat.client_id == self.client_test.pk
        assert Achat.objects.filter(pk=achat.pk).exists()

    def test_barista_ne_peut_pas_anonymiser(self):
        with pytest.raises(PermissionDenied):
            anonymiser_client(
                self.client_test.pk,
                self.barista,
            )
        self.client_test.refresh_from_db()
        assert not self.client_test.est_anonymise
        assert self.client_test.nom == "Alice Dupont"

    def test_impossible_anonymiser_deux_fois(self):
        anonymiser_client(
            self.client_test.pk,
            self.proprietaire,
        )
        with pytest.raises(ValueError, match="deja anonymise"):
            anonymiser_client(
                self.client_test.pk,
                self.proprietaire,
            )

    def test_impossible_anonymiser_compte_fusionne(self):
        principal = Client.objects.create(
            nom="Alice Principale",
            telephone="5559876543",
        )
        Fidelite.objects.get_or_create(
            client=principal,
        )
        fusionner_clients(
            principal.pk,
            self.client_test.pk,
            self.proprietaire,
        )
        with pytest.raises(ValueError, match="compte fusionne"):
            anonymiser_client(
                self.client_test.pk,
                self.proprietaire,
            )

    def test_anonymisation_conserve_cartes(self):
        carte = CartePrepayee.objects.create(
            client=self.client_test,
            cafes_restants=8,
            active=True,
        )
        anonymiser_client(
            self.client_test.pk,
            self.proprietaire,
        )
        carte.refresh_from_db()
        assert carte.client_id == self.client_test.pk
        cafes_conserves_attendus = 8
        assert carte.cafes_restants == cafes_conserves_attendus
        assert CartePrepayee.objects.filter(pk=carte.pk).exists()


class AnonymisationClientInterfaceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_interface_anonymisation",
            password=MOT_DE_PASSE_TEST,
        )
        self.barista = user_model.objects.create_user(
            username="barista_interface_anonymisation",
            password=MOT_DE_PASSE_TEST,
        )
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe_gerant)
        self.client_test = Client.objects.create(
            nom="Alice Dupont",
            telephone="5551234567",
            courriel="alice@example.com",
        )
        Fidelite.objects.get_or_create(
            client=self.client_test,
        )
        self.url = reverse(
            "loyalty:anonymisation_client",
        )
        preparer_contexte_v3(self)

    def test_proprietaire_peut_ouvrir_page(self):
        self.client.force_login(self.proprietaire)
        reponse = self.client.get(self.url)
        assert reponse.status_code == HTTPStatus.OK

    def test_barista_ne_peut_pas_ouvrir_page(self):
        self.client.force_login(self.barista)
        reponse = self.client.get(self.url)
        assert reponse.status_code == HTTPStatus.FORBIDDEN

    def test_utilisateur_non_connecte_est_redirige(self):
        reponse = self.client.get(self.url)
        assert reponse.status_code == HTTPStatus.FOUND

    def test_proprietaire_peut_anonymiser_client(self):
        self.client.force_login(self.proprietaire)
        reponse = self.client.post(
            self.url,
            {
                "client": self.client_test.pk,
                "confirmation": "on",
            },
        )
        assert reponse.status_code == HTTPStatus.FOUND
        self.client_test.refresh_from_db()
        assert self.client_test.est_anonymise
        assert self.client_test.nom == "Client anonymise"
        assert self.client_test.telephone is None

    def test_confirmation_obligatoire(self):
        self.client.force_login(self.proprietaire)
        reponse = self.client.post(
            self.url,
            {
                "client": self.client_test.pk,
            },
        )
        assert reponse.status_code == HTTPStatus.OK
        self.client_test.refresh_from_db()
        assert not self.client_test.est_anonymise
        assert reponse.context["form"].errors

    def test_client_deja_anonymise_est_refuse(self):
        self.client_test.est_anonymise = True
        self.client_test.save(
            update_fields=["est_anonymise"],
        )
        self.client.force_login(self.proprietaire)
        reponse = self.client.post(
            self.url,
            {
                "client": self.client_test.pk,
                "confirmation": "on",
            },
        )
        assert reponse.status_code == HTTPStatus.OK
        assert reponse.context["form"].errors
        self.client_test.refresh_from_db()
        assert self.client_test.est_anonymise


class ProtectionClientInactifTests(TestCase):
    def setUp(self):
        self.client_test = Client.objects.create(
            nom="Client Test",
            telephone="5551112222",
        )
        Fidelite.objects.get_or_create(
            client=self.client_test,
        )
        preparer_contexte_v3(self)

    def test_client_actif_est_accepte(self):
        resultat = verifier_client_actif(
            self.client_test,
        )
        assert resultat

    def test_client_anonymise_est_refuse(self):
        self.client_test.est_anonymise = True
        self.client_test.save(
            update_fields=["est_anonymise"],
        )
        with pytest.raises(ValueError, match="anonymise"):
            verifier_client_actif(
                self.client_test,
            )

    def test_client_fusionne_est_refuse(self):
        self.client_test.est_fusionne = True
        self.client_test.save(
            update_fields=["est_fusionne"],
        )
        with pytest.raises(ValueError, match="fusionne"):
            verifier_client_actif(
                self.client_test,
            )

    def test_achat_client_anonymise_est_refuse(self):
        self.client_test.est_anonymise = True
        self.client_test.save(
            update_fields=["est_anonymise"],
        )
        with pytest.raises(ValueError, match="anonymise"):
            enregistrer_achat_payant(
                self.client_test,
                employe=self.barista_v3,
            )
        assert Achat.objects.filter(client=self.client_test).count() == 0

    def test_achat_client_fusionne_est_refuse(self):
        self.client_test.est_fusionne = True
        self.client_test.save(
            update_fields=["est_fusionne"],
        )
        with pytest.raises(ValueError, match="fusionne"):
            enregistrer_achat_payant(
                self.client_test,
                employe=self.barista_v3,
            )
        assert Achat.objects.filter(client=self.client_test).count() == 0


class JournalAuditTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_audit",
            password=MOT_DE_PASSE_TEST,
        )
        preparer_contexte_v3(self)

    def test_creation_journal_audit(self):
        """
        Verifie qu'une entree d'audit peut etre creee.
        """
        objet_id_attendu = 10
        journal = JournalAudit.objects.create(
            utilisateur=self.gerant,
            action=JournalAudit.TypeAction.FUSION,
            objet_id=objet_id_attendu,
            description="Fusion de clients",
        )
        assert journal.action == JournalAudit.TypeAction.FUSION
        assert journal.utilisateur == self.gerant
        assert journal.objet_id == objet_id_attendu

    def test_date_action_automatique(self):
        """
        Verifie que la date est ajoutee automatiquement.
        """
        journal = JournalAudit.objects.create(
            utilisateur=self.gerant,
            action=JournalAudit.TypeAction.ANONYMISATION,
            objet_id=20,
        )
        assert journal.date_action is not None

    def test_utilisateur_facultatif(self):
        """
        Verifie qu'une entree reste possible
        sans utilisateur associe.
        """
        journal = JournalAudit.objects.create(
            utilisateur=None,
            action=JournalAudit.TypeAction.ANNULATION_ACHAT,
            objet_id=30,
        )
        assert journal.utilisateur is None
        assert JournalAudit.objects.count() == 1

    def test_affichage_journal(self):
        """
        Verifie la representation textuelle du journal.
        """
        journal = JournalAudit.objects.create(
            utilisateur=self.gerant,
            action=JournalAudit.TypeAction.REGLE_FIDELITE,
            objet_id=40,
        )
        affichage = str(journal)
        assert "Modification de regle" in affichage


class JournalAuditIntegrationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_integration",
            password=MOT_DE_PASSE_TEST,
        )
        groupe, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe)
        self.client1 = Client.objects.create(
            nom="Client Principal",
            telephone="1111111111",
        )
        self.client2 = Client.objects.create(
            nom="Client Secondaire",
            telephone="2222222222",
        )
        Fidelite.objects.get_or_create(
            client=self.client1,
        )
        Fidelite.objects.get_or_create(
            client=self.client2,
        )
        preparer_contexte_v3(self)

    def test_fusion_cree_journal_audit(self):
        """
        Une fusion reussie doit etre journalisee.
        """
        nombre_avant = JournalAudit.objects.count()
        fusionner_clients(
            client_principal_id=self.client1.pk,
            client_secondaire_id=self.client2.pk,
            gerant=self.proprietaire,
        )
        assert JournalAudit.objects.count() == nombre_avant + 1
        assert JournalAudit.objects.filter(
            action=JournalAudit.TypeAction.FUSION,
        ).exists()

    def test_anonymisation_cree_journal_audit(self):
        """
        Une anonymisation reussie doit etre journalisee.
        """
        nombre_avant = JournalAudit.objects.count()
        anonymiser_client(
            client_id=self.client1.pk,
            gerant=self.proprietaire,
        )
        assert JournalAudit.objects.count() == nombre_avant + 1
        assert JournalAudit.objects.filter(
            action=JournalAudit.TypeAction.ANONYMISATION,
            objet_id=self.client1.pk,
        ).exists()

    def test_fusion_refusee_ne_cree_pas_audit(self):
        """
        Une fusion invalide ne doit pas produire
        d'audit de fusion reussie.
        """
        nombre_avant = JournalAudit.objects.count()
        with pytest.raises(ValueError, match="lui-meme"):
            fusionner_clients(
                client_principal_id=self.client1.pk,
                client_secondaire_id=self.client1.pk,
                gerant=self.proprietaire,
            )
        assert JournalAudit.objects.count() == nombre_avant

    def test_anonymisation_refusee_ne_cree_pas_audit(self):
        """
        Une deuxieme anonymisation doit etre refusee
        sans creer un nouvel audit.
        """
        anonymiser_client(
            client_id=self.client1.pk,
            gerant=self.proprietaire,
        )
        nombre_avant = JournalAudit.objects.count()
        with pytest.raises(ValueError, match="deja anonymise"):
            anonymiser_client(
                client_id=self.client1.pk,
                gerant=self.proprietaire,
            )
        assert JournalAudit.objects.count() == nombre_avant


class JournalAuditInterfaceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_audit_interface",
            password=MOT_DE_PASSE_TEST,
        )
        self.employe = user_model.objects.create_user(
            username="employe_audit_interface",
            password=MOT_DE_PASSE_TEST,
        )
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe_gerant)
        self.url = reverse("loyalty:journal_audit")
        preparer_contexte_v3(self)

    def test_gerant_peut_consulter_journal(self):
        """
        Un gerant peut consulter le journal.
        """
        self.client.force_login(self.gerant)
        response = self.client.get(self.url)
        assert response.status_code == HTTPStatus.OK
        self.assertTemplateUsed(
            response,
            "loyalty/journal_audit.html",
        )

    def test_employe_ne_peut_pas_consulter_journal(self):
        """
        Un employe ordinaire doit recevoir HTTP 403.
        """
        self.client.force_login(self.employe)
        response = self.client.get(self.url)
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_utilisateur_non_connecte_est_redirige(self):
        """
        Un visiteur non connecte doit etre redirige.
        """
        response = self.client.get(self.url)
        assert response.status_code == HTTPStatus.FOUND
        assert "next=" in response["Location"]

    def test_journal_affiche_operations(self):
        """
        Les operations enregistrees doivent apparaitre.
        """
        JournalAudit.objects.create(
            utilisateur=self.gerant,
            action=JournalAudit.TypeAction.FUSION,
            objet_id=15,
            description="Fusion de deux clients",
        )
        self.client.force_login(self.proprietaire)
        response = self.client.get(self.url)
        self.assertContains(
            response,
            "Fusion de deux clients",
        )
        self.assertContains(
            response,
            "Fusion de clients",
        )

    def test_journal_affiche_plus_recent_en_premier(self):
        """
        Les operations recentes apparaissent en premier.
        """
        ancien = JournalAudit.objects.create(
            utilisateur=self.gerant,
            action=JournalAudit.TypeAction.FUSION,
            objet_id=10,
            description="Operation ancienne",
        )
        recent = JournalAudit.objects.create(
            utilisateur=self.gerant,
            action=JournalAudit.TypeAction.ANONYMISATION,
            objet_id=20,
            description="Operation recente",
        )
        maintenant = timezone.now()
        JournalAudit.objects.filter(
            pk=ancien.pk,
        ).update(
            date_action=maintenant - timezone.timedelta(days=2),
        )
        JournalAudit.objects.filter(
            pk=recent.pk,
        ).update(
            date_action=maintenant,
        )
        self.client.force_login(self.proprietaire)
        response = self.client.get(self.url)
        journaux = list(response.context["journaux"])
        assert journaux[0].pk == recent.pk
        assert journaux[1].pk == ancien.pk


class PermissionsEmployesTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.barista = user_model.objects.create_user(
            username="barista_test",
            password=MOT_DE_PASSE_TEST,
        )
        self.gerant = user_model.objects.create_user(
            username="gerant_test",
            password=MOT_DE_PASSE_TEST,
        )
        groupe_barista, _ = Group.objects.get_or_create(
            name="Barista",
        )
        groupe_gerant, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.barista.groups.add(groupe_barista)
        self.gerant.groups.add(groupe_gerant)
        preparer_contexte_v3(self)

    def test_barista_ne_peut_pas_acceder_aux_rapports(self):
        self.client.force_login(self.barista)
        response = self.client.get(
            reverse("loyalty:rapport_statistiques"),
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_gerant_peut_acceder_aux_rapports(self):
        self.client.force_login(self.gerant)
        response = self.client.get(
            reverse("loyalty:rapport_statistiques"),
        )
        assert response.status_code == HTTPStatus.OK
        # ==========================================

    # TESTS DES PERMISSIONS : FUSION DES CLIENTS
    # ==========================================

    def test_barista_ne_peut_pas_fusionner_clients(self):
        self.client.force_login(self.barista)
        response = self.client.get(
            reverse("loyalty:fusion_clients"),
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_proprietaire_peut_acceder_fusion_clients(self):
        self.client.force_login(self.proprietaire)
        response = self.client.get(
            reverse("loyalty:fusion_clients"),
        )
        assert response.status_code == HTTPStatus.OK

    # ==========================================
    # TESTS DES PERMISSIONS : ANONYMISATION
    # ==========================================

    def test_barista_ne_peut_pas_anonymiser_client(self):
        self.client.force_login(self.barista)
        response = self.client.get(
            reverse("loyalty:anonymisation_client"),
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_proprietaire_peut_acceder_anonymisation(self):
        self.client.force_login(self.proprietaire)
        response = self.client.get(
            reverse("loyalty:anonymisation_client"),
        )
        assert response.status_code == HTTPStatus.OK

    # ==========================================
    # TESTS DES PERMISSIONS : JOURNAL D'AUDIT
    # ==========================================

    def test_barista_ne_peut_pas_consulter_audit(self):
        self.client.force_login(self.barista)
        response = self.client.get(
            reverse("loyalty:journal_audit"),
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_gerant_peut_consulter_audit(self):
        self.client.force_login(self.gerant)
        response = self.client.get(
            reverse("loyalty:journal_audit"),
        )
        assert response.status_code == HTTPStatus.OK


class AnnulationAchatTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.gerant = user_model.objects.create_user(
            username="gerant_annulation",
            password=MOT_DE_PASSE_TEST,
        )
        groupe, _ = Group.objects.get_or_create(
            name="Gerant",
        )
        self.gerant.groups.add(groupe)
        self.client_cafe = Client.objects.create(
            nom="Client Test Annulation",
        )
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=(timezone.now() - timedelta(days=1)),
            cree_par=self.gerant,
        )
        preparer_contexte_v3(self)

    def test_annulation_recompense_disponible(self):
        # Enregistrer 10 achats payants
        achats = [
            enregistrer_achat_payant(
                self.client_cafe,
                employe=self.gerant,
            )
            for _ in range(10)
        ]
        fidelite = Fidelite.objects.get(
            client=self.client_cafe,
        )
        assert fidelite.recompenses == 1
        # Annuler le 10e achat
        annulation = annuler_achat_payant(
            achat_id=achats[-1].pk,
            gerant=self.gerant,
            motif="Achat attribue au mauvais client",
        )
        fidelite.refresh_from_db()
        progression_restituee = 9
        assert fidelite.progression == progression_restituee
        assert fidelite.recompenses == 0
        assert fidelite.dette_etampes == 0
        assert annulation.gerant == self.gerant
        assert Annulation.objects.filter(achat=achats[-1]).exists()

    def test_annulation_recompense_deja_consommee(self):
        # Enregistrer 10 achats
        achats = [
            enregistrer_achat_payant(
                self.client_cafe,
                employe=self.gerant,
            )
            for _ in range(10)
        ]
        # Consommer le cafe gratuit
        utiliser_recompense(
            self.client_cafe,
            employe=self.gerant,
        )
        # Annuler le 10e achat
        annuler_achat_payant(
            achat_id=achats[-1].pk,
            gerant=self.gerant,
            motif="Erreur de client",
        )
        fidelite = Fidelite.objects.get(
            client=self.client_cafe,
        )
        assert fidelite.progression == 0
        assert fidelite.recompenses == 0
        assert fidelite.dette_etampes == 1

    def test_impossible_annuler_deux_fois(self):
        achat = enregistrer_achat_payant(
            self.client_cafe,
            employe=self.gerant,
        )
        annuler_achat_payant(
            achat_id=achat.pk,
            gerant=self.gerant,
            motif="Premiere annulation",
        )
        with pytest.raises(ValueError, match="deja ete annule"):
            annuler_achat_payant(
                achat_id=achat.pk,
                gerant=self.gerant,
                motif="Deuxieme annulation",
            )


class MultisiteV3Tests(TestCase):
    def setUp(self):
        self.a = Succursale.objects.create(code="V3A", nom="Cafe A")
        self.b = Succursale.objects.create(code="V3B", nom="Cafe B")
        self.barista = creer_employe_v3("v3_barista", "Barista", self.a, self.b)
        self.ga = creer_employe_v3("v3_ga", "Gerant", self.a)
        self.gb = creer_employe_v3("v3_gb", "Gerant", self.b)
        self.owner = creer_employe_v3("v3_owner", "Proprietaire", staff=True)
        self.cafe_client = Client.objects.create(nom="Client multisite")
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=timezone.now() - timedelta(minutes=1),
        )

    def achat(self, succursale):
        return enregistrer_achat_payant(
            self.cafe_client,
            employe=self.barista,
            succursale=succursale,
        )

    def test_code_unique(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Succursale.objects.create(code=self.a.code, nom="Doublon")

    def test_affectation_unique(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            AffectationSuccursale.objects.create(employe=self.ga, succursale=self.a)

    def test_barista_multisite(self):
        assert set(obtenir_succursales_autorisees(self.barista)) == {self.a, self.b}
        with pytest.raises(PermissionDenied):
            obtenir_succursale_active(self.barista)

    def test_gerant_monosite(self):
        assert obtenir_succursale_active(self.ga) == self.a
        with pytest.raises(PermissionDenied):
            verifier_acces_succursale(self.ga, self.b)

    def test_gerant_double_affectation_refuse_acces(self):
        AffectationSuccursale.objects.create(employe=self.ga, succursale=self.b)
        assert not obtenir_succursales_autorisees(self.ga).exists()

    def test_succursale_inactive(self):
        self.b.active = False
        self.b.save()
        with pytest.raises(PermissionDenied):
            self.achat(self.b)
        assert not Achat.objects.filter(client=self.cafe_client).exists()

    def test_fidelite_globale(self):
        for _ in range(9):
            self.achat(self.a)
        self.achat(self.b)
        fidelite = Fidelite.objects.get(client=self.cafe_client)
        assert (fidelite.progression, fidelite.recompenses) == (0, 1)
        gratuit = utiliser_recompense(
            self.cafe_client,
            employe=self.barista,
            succursale=self.a,
        )
        assert gratuit.succursale == self.a
        fidelite.refresh_from_db()
        assert fidelite.recompenses == 0
        assert (
            Achat.objects.filter(succursale=self.b, client=self.cafe_client).count()
            == 1
        )

    def test_carte_globale(self):
        carte = emettre_carte_prepayee(
            self.cafe_client,
            employe=self.barista,
            succursale=self.a,
        )
        achat = utiliser_carte_prepayee(carte, employe=self.barista, succursale=self.b)
        carte.refresh_from_db()
        assert carte.cafes_restants == NOMBRE_CAFES_APRES_CONSOMMATION
        assert carte.emission.succursale == self.a
        assert achat.succursale == self.b
        with pytest.raises(PermissionDenied):
            annuler_utilisation_carte(achat.pk, self.ga, "Hors site")
        annulation = annuler_utilisation_carte(achat.pk, self.gb, "Erreur")
        assert annulation.succursale == self.b
        carte.refresh_from_db()
        assert carte.cafes_restants == NOMBRE_CAFES_CARTE_PREPAYEE

    def test_annulation_achat_permissions(self):
        achat = self.achat(self.b)
        for utilisateur in (self.ga, self.barista):
            with (
                self.subTest(utilisateur=utilisateur.username),
                pytest.raises(PermissionDenied),
            ):
                annuler_achat_payant(achat.pk, utilisateur, "Interdit")
        assert not Annulation.objects.filter(achat=achat).exists()
        annulation = annuler_achat_payant(achat.pk, self.owner, "Correction")
        assert annulation.succursale == self.b

    def test_annulation_vente_permissions(self):
        carte = emettre_carte_prepayee(
            self.cafe_client,
            employe=self.barista,
            succursale=self.a,
        )
        with pytest.raises(PermissionDenied):
            annuler_vente_carte(carte.emission.pk, self.gb, "Interdit")
        annulation = annuler_vente_carte(carte.emission.pk, self.ga, "Correction")
        assert annulation.succursale == self.a

    def test_rapport_local_global(self):
        self.achat(self.a)
        self.achat(self.b)
        jour = timezone.localdate()
        rapport_a = generer_rapport(jour, jour, succursale=self.a)
        rapport_b = generer_rapport(jour, jour, succursale=self.b)
        rapport_reseau = generer_rapport(jour, jour)
        assert rapport_a["cafes_payants"] == 1
        assert rapport_b["cafes_payants"] == 1
        achats_reseau_attendus = 2
        assert rapport_reseau["cafes_payants"] == achats_reseau_attendus

    def test_rapport_parametre_falsifie(self):
        self.achat(self.b)
        self.client.force_login(self.ga)
        jour = timezone.localdate().isoformat()
        response = self.client.get(
            reverse("loyalty:rapport_statistiques"),
            {"date_debut": jour, "date_fin": jour, "succursale": self.b.pk},
        )
        assert response.status_code == HTTPStatus.OK
        assert response.context["rapport"]["cafes_payants"] == 0

    def test_selection_succursale_interdite(self):
        self.client.force_login(self.ga)
        response = self.client.post(
            reverse("loyalty:choisir_succursale"),
            {"succursale_id": self.b.pk},
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_annulation_post_interdite(self):
        achat = self.achat(self.b)
        self.client.force_login(self.ga)
        response = self.client.post(
            reverse("loyalty:annuler_transaction"),
            {
                "type_transaction": "payant",
                "transaction_id": achat.pk,
                "motif": "Interdit",
            },
        )
        assert response.status_code == HTTPStatus.FORBIDDEN
        assert not Annulation.objects.filter(achat=achat).exists()

    def test_operations_globales_interdites_gerant(self):
        autre = Client.objects.create(nom="Autre")
        with pytest.raises(PermissionDenied):
            fusionner_clients(self.cafe_client.pk, autre.pk, self.ga)
        with pytest.raises(PermissionDenied):
            anonymiser_client(self.cafe_client.pk, self.ga)
        for nom in ("fusion_clients", "anonymisation_client"):
            self.client.force_login(self.ga)
            assert (
                self.client.get(reverse("loyalty:" + nom)).status_code
                == HTTPStatus.FORBIDDEN
            )

    def test_regle_proprietaire(self):
        future = timezone.now() + timedelta(days=10)
        with pytest.raises(PermissionDenied):
            programmer_regle_fidelite(12, future, self.ga)
        regle = programmer_regle_fidelite(12, future, self.owner)
        assert regle.cree_par == self.owner
        assert JournalAudit.objects.filter(
            action=JournalAudit.TypeAction.REGLE_FIDELITE,
            objet_id=regle.pk,
            succursale__isnull=True,
        ).exists()
        assert obtenir_regle_fidelite().seuil == SEUIL_FIDELITE_STANDARD

    def test_audit_local_global(self):
        local = JournalAudit.objects.create(
            utilisateur=self.ga,
            succursale=self.a,
            action=JournalAudit.TypeAction.ANNULATION_ACHAT,
            description="Local A",
        )
        autre = JournalAudit.objects.create(
            utilisateur=self.gb,
            succursale=self.b,
            action=JournalAudit.TypeAction.ANNULATION_ACHAT,
            description="Local B",
        )
        global_ = JournalAudit.objects.create(
            utilisateur=self.owner,
            action=JournalAudit.TypeAction.FUSION,
            description="Global",
        )
        self.client.force_login(self.ga)
        response = self.client.get(reverse("loyalty:journal_audit"))
        assert response.status_code == HTTPStatus.OK
        assert set(response.context["journaux"]) == {local}
        self.client.force_login(self.owner)
        response = self.client.get(reverse("loyalty:journal_audit"))
        assert response.status_code == HTTPStatus.OK
        assert {local, autre, global_}.issubset(set(response.context["journaux"]))

    def test_admin_permissions(self):
        request = RequestFactory().get("/admin/")
        request.user = self.owner
        assert admin.site.get_model_admin(Succursale).has_add_permission(request)
        for modele in (Achat, Client, Fidelite, CartePrepayee):
            interface = admin.site.get_model_admin(modele)
            assert interface.has_view_permission(request)
            assert not interface.has_add_permission(request)
            assert not interface.has_change_permission(request)
            assert not interface.has_delete_permission(request)
        assert not admin.site.get_model_admin(
            get_user_model(),
        ).has_change_permission(request)
        request.user = self.ga
        assert not admin.site.get_model_admin(Succursale).has_add_permission(request)

    def test_admin_double_affectation_gerant(self):
        form = AffectationSuccursaleAdminForm(
            data={"employe": self.ga.pk, "succursale": self.b.pk, "active": True},
        )
        assert not form.is_valid()
        assert "succursale" in form.errors


class PromotionSelectionTests(TestCase):
    def setUp(self):
        self.a = Succursale.objects.create(code="PROMOA", nom="Café A")
        self.b = Succursale.objects.create(code="PROMOB", nom="Café B")
        self.owner = creer_employe_v3(
            "promotion_owner",
            "Proprietaire",
            staff=True,
        )
        self.now = timezone.now()

    def creer(self, **kwargs):
        valeurs = {
            "nom": "Promotion test",
            "type_promotion": Promotion.TypePromotion.TEMPORAIRE,
            "nombre_etampes": 2,
            "date_debut": self.now - timedelta(days=1),
            "date_fin": self.now + timedelta(days=7),
            "cree_par": self.owner,
        }
        valeurs.update(kwargs)
        return Promotion.objects.create(**valeurs)

    def test_promotion_temporaire_valide(self):
        promotion = self.creer(nom="Temporaire")
        selection = obtenir_promotion_applicable(
            self.a,
            date_operation=self.now,
        )
        assert selection == promotion
        assert (
            obtenir_nombre_etampes_pour_achat(self.a, date_operation=self.now)
            == promotion.nombre_etampes
        )

    def test_promotion_recurrente_le_mardi(self):
        mardi = self.now + timedelta(
            days=((1 - timezone.localtime(self.now).weekday()) % 7),
        )
        promotion = Promotion.objects.create(
            nom="Mardi",
            type_promotion=Promotion.TypePromotion.RECURRENTE,
            nombre_etampes=3,
            date_debut=self.now - timedelta(days=1),
            jour_semaine=1,
            succursale=None,
            cree_par=self.owner,
        )
        assert obtenir_promotion_applicable(self.a, date_operation=mardi) == promotion

    def test_promotion_hors_periode(self):
        promotion = self.creer(
            date_fin=self.now - timedelta(minutes=1),
            date_debut=self.now - timedelta(days=2),
        )
        assert promotion is not None
        assert obtenir_promotion_applicable(self.a, date_operation=self.now) is None

    def test_date_fin_naive_refusee(self):
        promotion = Promotion(
            nom="Date fin naïve",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=2,
            date_debut=self.now + timedelta(days=1),
            date_fin=timezone.now().replace(tzinfo=None),
            cree_par=self.owner,
        )
        with pytest.raises(ValidationError):
            promotion.full_clean()

    def test_terminaison_future_refusee(self):
        promotion = self.creer(
            date_debut=self.now - timedelta(days=1),
            date_fin=self.now + timedelta(days=5),
        )
        with pytest.raises(ValidationError):
            terminer_promotion(
                promotion.pk,
                self.owner,
                self.now + timedelta(days=1),
            )

    def test_promotion_terminee(self):
        promotion = self.creer(nom="Terminée")
        promotion.terminer(self.now)
        promotion.save(update_fields=["est_terminee", "date_terminaison"])
        assert obtenir_promotion_applicable(self.a, date_operation=self.now) is None
        promotion.refresh_from_db()
        assert promotion.est_terminee

    def test_promotion_locale_dans_bonne_succursale(self):
        promotion = self.creer(succursale=self.a)
        assert (
            obtenir_promotion_applicable(self.a, date_operation=self.now) == promotion
        )

    def test_promotion_locale_dans_autre_succursale(self):
        self.creer(succursale=self.a)
        assert obtenir_promotion_applicable(self.b, date_operation=self.now) is None

    def test_promotion_globale(self):
        promotion = self.creer(succursale=None)
        assert (
            obtenir_promotion_applicable(self.b, date_operation=self.now) == promotion
        )

    def test_deux_promotions_simultanees(self):
        globale = self.creer(nom="Globale 2", nombre_etampes=2)
        locale = self.creer(
            nom="Locale 3",
            nombre_etampes=3,
            succursale=self.a,
        )
        assert obtenir_promotion_applicable(self.a, date_operation=self.now) == locale
        assert obtenir_promotion_applicable(self.b, date_operation=self.now) == globale

    def test_egalite_locale_avant_globale(self):
        globale = self.creer(nom="Globale", nombre_etampes=2)
        locale = self.creer(
            nom="Locale",
            nombre_etampes=2,
            succursale=self.a,
        )
        assert obtenir_promotion_applicable(self.a, date_operation=self.now) == locale
        assert obtenir_promotion_applicable(self.b, date_operation=self.now) == globale

    def test_identifiant_stable_en_cas_degalite(self):
        premiere = self.creer(nom="Première", nombre_etampes=2)
        seconde = self.creer(nom="Seconde", nombre_etampes=2)
        assert premiere.pk < seconde.pk
        assert obtenir_promotion_applicable(self.a, date_operation=self.now) == premiere

    def test_creation_retroactive_refusee(self):
        promotion = Promotion(
            nom="Rétroactive",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=2,
            date_debut=self.now - timedelta(days=1),
            date_fin=self.now + timedelta(days=1),
            cree_par=self.owner,
        )
        with pytest.raises(ValidationError):
            promotion.full_clean()

    def test_configuration_invalide(self):
        temporaire = Promotion(
            nom="Sans fin",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=2,
            date_debut=self.now + timedelta(days=1),
            date_fin=None,
            jour_semaine=None,
            cree_par=self.owner,
        )
        with pytest.raises(ValidationError):
            temporaire.full_clean()

        recurrente = Promotion(
            nom="Sans jour",
            type_promotion=Promotion.TypePromotion.RECURRENTE,
            nombre_etampes=2,
            date_debut=self.now + timedelta(days=1),
            jour_semaine=None,
            cree_par=self.owner,
        )
        with pytest.raises(ValidationError):
            recurrente.full_clean()

        trop_faible = Promotion(
            nom="Une étampe",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=1,
            date_debut=self.now + timedelta(days=1),
            date_fin=self.now + timedelta(days=2),
            cree_par=self.owner,
        )
        with pytest.raises(ValidationError):
            trop_faible.full_clean()

    def test_absence_de_promotion(self):
        assert obtenir_nombre_etampes_pour_achat(self.a, date_operation=self.now) == 1

    def test_creation_autorisee_aujourdhui(self):
        fuseau = ZoneInfo("America/Toronto")
        aujourd_hui = timezone.localtime(self.now, fuseau).replace(
            hour=12,
            minute=0,
            second=0,
            microsecond=0,
        )
        promotion = creer_promotion(
            utilisateur=self.owner,
            promotion=Promotion(
                nom="Aujourd'hui",
                type_promotion=Promotion.TypePromotion.TEMPORAIRE,
                nombre_etampes=2,
                date_debut=aujourd_hui,
                date_fin=aujourd_hui + timedelta(days=1),
                succursale=self.a,
            ),
        )
        assert promotion.nom == "Aujourd'hui"

    def test_creation_retroactive_par_service_refusee(self):
        fuseau = ZoneInfo("America/Toronto")
        hier = timezone.localtime(self.now, fuseau) - timedelta(days=1)
        with pytest.raises(ValidationError):
            creer_promotion(
                utilisateur=self.owner,
                promotion=Promotion(
                    nom="Hier",
                    type_promotion=Promotion.TypePromotion.TEMPORAIRE,
                    nombre_etampes=2,
                    date_debut=hier,
                    date_fin=hier + timedelta(days=2),
                    succursale=self.a,
                ),
            )

    def test_modification_promotion_active_autorisee(self):
        promotion = self.creer(
            nom="Active",
            date_debut=self.now - timedelta(days=2),
            date_fin=self.now + timedelta(days=5),
        )
        promotion.full_clean()
        modifiee = modifier_promotion(
            promotion.pk,
            self.owner,
            nom="Active modifiée",
        )
        modifiee.refresh_from_db()
        assert modifiee.nom == "Active modifiée"

    def test_modification_date_debut_refusee(self):
        promotion = self.creer(
            date_debut=self.now - timedelta(days=1),
            date_fin=self.now + timedelta(days=5),
        )
        with pytest.raises(ValidationError):
            modifier_promotion(
                promotion.pk,
                self.owner,
                date_debut=self.now + timedelta(days=1),
            )

    def test_terminaison_exclut_immediatement(self):
        promotion = self.creer(
            date_debut=self.now - timedelta(days=1),
            date_fin=self.now + timedelta(days=5),
        )
        termine = terminer_promotion(
            promotion.pk,
            self.owner,
            date_terminaison=self.now,
        )
        termine.refresh_from_db()
        assert termine.est_terminee
        assert obtenir_promotion_applicable(self.a, date_operation=self.now) is None


class PromotionAchatTests(TestCase):
    def setUp(self):
        self.a = Succursale.objects.create(code="ACHPA", nom="Café achats A")
        self.b = Succursale.objects.create(code="ACHPB", nom="Café achats B")
        self.owner = creer_employe_v3(
            "achat_owner",
            "Proprietaire",
            staff=True,
        )
        self.barista = creer_employe_v3(
            "achat_barista",
            "Barista",
            self.a,
            self.b,
        )
        self.client = Client.objects.create(nom="Client promotions")
        Fidelite.objects.create(client=self.client)
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=timezone.now() - timedelta(days=1),
        )

    def creer_promotion(self, nombre, succursale=None, nom=None):
        maintenant = timezone.now()
        return Promotion.objects.create(
            nom=nom or f"Promotion {nombre}",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=nombre,
            date_debut=maintenant - timedelta(days=1),
            date_fin=maintenant + timedelta(days=7),
            succursale=succursale,
            cree_par=self.owner,
        )

    def achat(self, succursale=None):
        return enregistrer_achat_payant(
            self.client,
            employe=self.barista,
            succursale=succursale or self.a,
        )

    def test_achat_normal_sans_promotion(self):
        achat = self.achat()
        fidelite = Fidelite.objects.get(client=self.client)
        assert achat.etampes_total_attribuees == 1
        assert achat.etampes_bonus == 0
        assert achat.etampes_ajoutees == 1
        assert achat.promotion is None
        assert fidelite.progression == 1

    def test_achats_avec_promotions_double_triple_quadruple(self):
        for nombre in (2, 3, 4):
            with self.subTest(nombre=nombre):
                promotion = self.creer_promotion(nombre)
                achat = self.achat()
                assert achat.promotion == promotion
                assert achat.etampes_total_attribuees == nombre
                assert achat.etampes_bonus == nombre - 1
                terminer_promotion(
                    promotion.pk,
                    self.owner,
                    timezone.now(),
                )
                Fidelite.objects.filter(client=self.client).update(
                    progression=0,
                    recompenses=0,
                    dette_etampes=0,
                )

    def test_promotions_globale_et_locale(self):
        globale = self.creer_promotion(2)
        achat_global = self.achat(self.a)
        assert achat_global.promotion == globale

        terminer_promotion(
            globale.pk,
            self.owner,
            timezone.now(),
        )
        locale = self.creer_promotion(3, succursale=self.a)
        achat_local = self.achat(self.a)
        autre = self.achat(self.b)
        assert achat_local.promotion == locale
        assert autre.promotion is None

    def test_achat_atteint_le_seuil(self):
        fidelite = Fidelite.objects.get(client=self.client)
        fidelite.progression = 8
        fidelite.save(update_fields=["progression"])
        self.creer_promotion(3)
        achat = self.achat()
        fidelite.refresh_from_db()
        assert achat.recompenses_generees == 1
        assert fidelite.progression == 1
        assert fidelite.recompenses == 1

    def test_achat_genere_plusieurs_recompenses(self):
        nombre_etampes = 25
        self.creer_promotion(nombre_etampes)
        achat = self.achat()
        fidelite = Fidelite.objects.get(client=self.client)
        recompenses_attendues = nombre_etampes // SEUIL_FIDELITE_STANDARD
        progression_attendue = nombre_etampes % SEUIL_FIDELITE_STANDARD
        assert achat.recompenses_generees == recompenses_attendues
        assert fidelite.progression == progression_attendue
        assert fidelite.recompenses == recompenses_attendues

    def test_remboursement_partiel_dette(self):
        fidelite = Fidelite.objects.get(client=self.client)
        dette_initiale = 2
        fidelite.dette_etampes = dette_initiale
        fidelite.save(update_fields=["dette_etampes"])
        promotion = self.creer_promotion(4)
        achat = self.achat()
        fidelite.refresh_from_db()
        etampes_nettes_attendues = promotion.nombre_etampes - dette_initiale
        bonus_attendu = promotion.nombre_etampes - 1
        assert achat.dette_remboursee == dette_initiale
        assert achat.etampes_ajoutees == etampes_nettes_attendues
        assert achat.etampes_bonus == bonus_attendu
        assert fidelite.dette_etampes == 0
        assert fidelite.progression == etampes_nettes_attendues

    def test_remboursement_complet_avec_bonus(self):
        fidelite = Fidelite.objects.get(client=self.client)
        dette_initiale = 3
        fidelite.dette_etampes = dette_initiale
        fidelite.save(update_fields=["dette_etampes"])
        promotion = self.creer_promotion(4)
        achat = self.achat()
        fidelite.refresh_from_db()
        etampes_nettes_attendues = promotion.nombre_etampes - dette_initiale
        bonus_attendu = promotion.nombre_etampes - 1
        assert achat.dette_remboursee == dette_initiale
        assert achat.etampes_ajoutees == etampes_nettes_attendues
        assert achat.etampes_bonus == bonus_attendu
        assert fidelite.dette_etampes == 0
        assert fidelite.progression == etampes_nettes_attendues

    def test_bonus_entierement_utilise_pour_dette(self):
        fidelite = Fidelite.objects.get(client=self.client)
        dette_initiale = 4
        fidelite.dette_etampes = dette_initiale
        fidelite.save(update_fields=["dette_etampes"])
        promotion = self.creer_promotion(4)
        achat = self.achat()
        fidelite.refresh_from_db()
        bonus_attendu = promotion.nombre_etampes - 1
        assert achat.dette_remboursee == dette_initiale
        assert achat.etampes_ajoutees == 0
        assert achat.etampes_bonus == bonus_attendu
        assert fidelite.dette_etampes == 0
        assert fidelite.progression == 0

    def test_prepaye_et_recompense_sans_bonus(self):
        carte = emettre_carte_prepayee(
            self.client,
            employe=self.barista,
            succursale=self.a,
        )
        achat_prepaye = utiliser_carte_prepayee(
            carte,
            employe=self.barista,
            succursale=self.a,
        )
        assert achat_prepaye.promotion is None
        assert achat_prepaye.etampes_bonus == 0
        assert achat_prepaye.etampes_total_attribuees == 0

        for _ in range(10):
            self.achat()
        achat_gratuit = utiliser_recompense(
            self.client,
            employe=self.barista,
            succursale=self.a,
        )
        assert achat_gratuit.promotion is None
        assert achat_gratuit.etampes_bonus == 0
        assert achat_gratuit.etampes_total_attribuees == 0

    def test_annulation_achat_promotionnel(self):
        promotion = self.creer_promotion(4)
        achat = self.achat()
        annulation = annuler_achat_payant(
            achat.pk,
            self.owner,
            "Erreur",
        )
        fidelite = Fidelite.objects.get(client=self.client)
        assert annulation.achat == achat
        assert achat.promotion == promotion
        assert fidelite.progression == 0
        assert Achat.objects.filter(pk=achat.pk).exists()

    def test_annulation_apres_modification_promotion(self):
        promotion = self.creer_promotion(4)
        achat = self.achat()
        modifier_promotion(
            promotion.pk,
            self.owner,
            nombre_etampes=10,
        )
        annuler_achat_payant(achat.pk, self.owner, "Erreur")
        achat.refresh_from_db()
        assert achat.promotion == promotion
        assert achat.etampes_bonus == promotion.nombre_etampes - 1

    def test_annulation_apres_terminaison_promotion(self):
        promotion = self.creer_promotion(3)
        achat = self.achat()
        terminer_promotion(
            promotion.pk,
            self.owner,
            timezone.now(),
        )
        annuler_achat_payant(achat.pk, self.owner, "Erreur")
        achat.refresh_from_db()
        assert achat.promotion == promotion
        assert achat.etampes_bonus == promotion.nombre_etampes - 1

    def test_annulation_apres_recompense_consommee(self):
        self.creer_promotion(10)
        achat = self.achat()
        gratuit = utiliser_recompense(
            self.client,
            employe=self.barista,
            succursale=self.a,
        )
        annuler_achat_payant(achat.pk, self.owner, "Erreur")
        fidelite = Fidelite.objects.get(client=self.client)
        assert gratuit.type_achat == Achat.TypeAchat.GRATUIT_FIDELITE
        assert fidelite.dette_etampes >= 0

    def test_annulation_achat_ayant_rembourse_dette(self):
        fidelite = Fidelite.objects.get(client=self.client)
        dette_initiale = 2
        fidelite.dette_etampes = dette_initiale
        fidelite.save(update_fields=["dette_etampes"])
        self.creer_promotion(4)
        achat = self.achat()
        annuler_achat_payant(achat.pk, self.owner, "Erreur")
        fidelite.refresh_from_db()
        assert fidelite.dette_etampes == dette_initiale

    def test_annulation_apres_achats_ulterieurs(self):
        promotion = self.creer_promotion(4)
        premier = self.achat()
        for _ in range(3):
            self.achat()
        annuler_achat_payant(premier.pk, self.owner, "Erreur")
        premier.refresh_from_db()
        assert premier.promotion == promotion

    def test_annulation_repetee_refusee(self):
        self.creer_promotion(2)
        achat = self.achat()
        annuler_achat_payant(achat.pk, self.owner, "Première")
        with pytest.raises(ValueError, match="deja ete annule"):
            annuler_achat_payant(achat.pk, self.owner, "Deuxième")

    def test_tracabilite_effets_historiques(self):
        promotion = self.creer_promotion(4)
        achat = self.achat()
        achat.refresh_from_db()
        assert achat.promotion == promotion
        assert achat.etampes_bonus == promotion.nombre_etampes - 1
        assert achat.etampes_total_attribuees == promotion.nombre_etampes
        assert achat.effets_traces


class PromotionInterfaceTests(TestCase):
    def setUp(self):
        self.a = Succursale.objects.create(code="UIPROMOA", nom="Café UI A")
        self.b = Succursale.objects.create(code="UIPROMOB", nom="Café UI B")
        self.owner = creer_employe_v3(
            "ui_owner",
            "Proprietaire",
            staff=True,
        )
        self.gerant = creer_employe_v3(
            "ui_gerant",
            "Gerant",
            self.a,
        )
        self.barista = creer_employe_v3(
            "ui_barista",
            "Barista",
            self.a,
            self.b,
        )
        self.now = timezone.now()
        self.futur = timezone.localtime(self.now) + timedelta(days=2)

    def creer_promotion(
        self,
        succursale=None,
        nom="Promotion UI",
    ):
        return Promotion.objects.create(
            nom=nom,
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=2,
            date_debut=self.now - timedelta(days=1),
            date_fin=self.now + timedelta(days=8),
            succursale=succursale,
            cree_par=self.owner,
        )

    def donnees_creation(self, succursale=None):
        return {
            "nom": "Promotion créée",
            "type_promotion": "TEMPORAIRE",
            "nombre_etampes": 3,
            "date_debut": self.futur.strftime("%Y-%m-%dT%H:%M"),
            "date_fin": (self.futur + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M"),
            "jour_semaine": "",
            "succursale": ("" if succursale is None else str(succursale.pk)),
        }

    def test_acces_proprietaire(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("loyalty:liste_promotions"),
        )
        assert response.status_code == HTTPStatus.OK

    def test_acces_gerant(self):
        self.client.force_login(self.gerant)
        response = self.client.get(
            reverse("loyalty:liste_promotions"),
        )
        assert response.status_code == HTTPStatus.OK

    def test_acces_lecture_barista(self):
        self.client.force_login(self.barista)
        response = self.client.get(
            reverse("loyalty:liste_promotions"),
        )
        assert response.status_code == HTTPStatus.OK

    def test_acces_anonyme_refuse(self):
        response = self.client.get(
            reverse("loyalty:liste_promotions"),
        )
        assert response.status_code == HTTPStatus.FOUND

    def test_creation_locale_par_gerant(self):
        self.client.force_login(self.gerant)
        response = self.client.post(
            reverse("loyalty:creer_promotion"),
            self.donnees_creation(self.a),
        )
        assert response.status_code == HTTPStatus.FOUND
        promotion = Promotion.objects.get(nom="Promotion créée")
        assert promotion.succursale == self.a

    def test_creation_globale_par_proprietaire(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("loyalty:creer_promotion"),
            self.donnees_creation(None),
        )
        assert response.status_code == HTTPStatus.FOUND
        promotion = Promotion.objects.get(nom="Promotion créée")
        assert promotion.succursale is None

    def test_creation_globale_refusee_au_gerant(self):
        self.client.force_login(self.gerant)
        response = self.client.post(
            reverse("loyalty:creer_promotion"),
            self.donnees_creation(None),
        )
        assert response.status_code in (200, 403)
        assert not Promotion.objects.filter(nom="Promotion créée").exists()

    def test_modification_promotion_active(self):
        promotion = self.creer_promotion(self.a)
        promotion.date_debut = timezone.now() - timedelta(days=1)
        promotion.save(update_fields=["date_debut"])
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse(
                "loyalty:modifier_promotion",
                args=[promotion.pk],
            ),
            {
                "nom": "Promotion modifiée",
                "type_promotion": "TEMPORAIRE",
                "nombre_etampes": 4,
                "date_debut": promotion.date_debut.strftime(
                    "%Y-%m-%dT%H:%M",
                ),
                "date_fin": promotion.date_fin.strftime(
                    "%Y-%m-%dT%H:%M",
                ),
                "jour_semaine": "",
                "succursale": str(self.a.pk),
            },
        )
        assert response.status_code == HTTPStatus.FOUND
        promotion.refresh_from_db()
        assert promotion.nom == "Promotion modifiée"

    def test_creation_retroactive_refusee_interface(self):
        self.client.force_login(self.owner)
        donnees = self.donnees_creation(self.a)
        donnees["date_debut"] = (
            timezone.localtime(self.now) - timedelta(days=1)
        ).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("loyalty:creer_promotion"),
            donnees,
        )
        assert response.status_code == HTTPStatus.OK
        assert not Promotion.objects.filter(nom="Promotion créée").exists()

    def test_modification_intersuccursale_refusee(self):
        promotion = self.creer_promotion(self.a)
        self.client.force_login(self.gerant)
        response = self.client.post(
            reverse(
                "loyalty:modifier_promotion",
                args=[promotion.pk],
            ),
            {
                "nom": promotion.nom,
                "type_promotion": promotion.type_promotion,
                "nombre_etampes": 4,
                "date_debut": promotion.date_debut.strftime(
                    "%Y-%m-%dT%H:%M",
                ),
                "date_fin": promotion.date_fin.strftime(
                    "%Y-%m-%dT%H:%M",
                ),
                "jour_semaine": "",
                "succursale": str(self.b.pk),
            },
        )
        assert response.status_code in (200, 403)
        promotion.refresh_from_db()
        assert promotion.succursale == self.a

    def test_terminaison_autorisee(self):
        promotion = self.creer_promotion(self.a)
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse(
                "loyalty:terminer_promotion",
                args=[promotion.pk],
            ),
        )
        assert response.status_code == HTTPStatus.FOUND
        promotion.refresh_from_db()
        assert promotion.est_terminee

    def test_terminaison_non_autorisee_barista(self):
        promotion = self.creer_promotion(self.a)
        self.client.force_login(self.barista)
        response = self.client.post(
            reverse(
                "loyalty:terminer_promotion",
                args=[promotion.pk],
            ),
        )
        assert response.status_code == HTTPStatus.FORBIDDEN
        promotion.refresh_from_db()
        assert not promotion.est_terminee

    def test_terminaison_get_refusee(self):
        promotion = self.creer_promotion(self.a)
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse(
                "loyalty:terminer_promotion",
                args=[promotion.pk],
            ),
        )
        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
        promotion.refresh_from_db()
        assert not promotion.est_terminee

    def test_affichage_bonus_apres_achat(self):
        promotion = self.creer_promotion(self.a)
        client = Client.objects.create(nom="Client interface")
        Fidelite.objects.create(client=client)
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=timezone.now() - timedelta(days=1),
        )
        self.client.force_login(self.barista)
        response = self.client.post(
            reverse(
                "loyalty:choisir_succursale",
            ),
            {"succursale_id": self.a.pk},
        )
        achat = enregistrer_achat_payant(
            client,
            employe=self.barista,
            succursale=self.a,
        )
        response = self.client.get(
            reverse(
                "loyalty:enregistrer_achat",
                args=[client.pk],
            ),
        )
        self.assertContains(response, "Étampes bonus")
        assert achat.promotion == promotion

    def test_historique_conserve_apres_modification(self):
        promotion = self.creer_promotion(self.a)
        client = Client.objects.create(nom="Client historique")
        Fidelite.objects.create(client=client)
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=timezone.now() - timedelta(days=1),
        )
        achat = enregistrer_achat_payant(
            client,
            employe=self.barista,
            succursale=self.a,
        )
        modifier_promotion(
            promotion.pk,
            self.owner,
            nombre_etampes=5,
        )
        achat.refresh_from_db()
        assert achat.promotion == promotion
        assert achat.etampes_bonus == 1


class RapportPromotionsTests(TestCase):
    def setUp(self):
        self.django_client = DjangoClient()
        self.a = Succursale.objects.create(code="RPA", nom="Rapport A")
        self.b = Succursale.objects.create(code="RPB", nom="Rapport B")
        self.owner = creer_employe_v3(
            "rapport_owner",
            "Proprietaire",
            staff=True,
        )
        self.gerant = creer_employe_v3(
            "rapport_gerant",
            "Gerant",
            self.a,
        )
        self.barista = creer_employe_v3(
            "rapport_barista",
            "Barista",
            self.a,
            self.b,
        )
        self.client_metier = Client.objects.create(nom="Client rapport")
        Fidelite.objects.create(client=self.client_metier)

    def creer_promotion(self, nombre, succursale=None, nom="Promo rapport"):
        maintenant = timezone.now()
        return Promotion.objects.create(
            nom=nom,
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=nombre,
            date_debut=maintenant - timedelta(days=30),
            date_fin=maintenant + timedelta(days=30),
            succursale=succursale,
            cree_par=self.owner,
        )

    def creer_achat(
        self,
        promotion,
        succursale,
        seuil=10,
        bonus=None,
    ):
        regle = (
            RegleFidelite.objects.filter(
                date_entree_vigueur__lte=timezone.now(),
            )
            .order_by("-date_entree_vigueur")
            .first()
        )
        if regle is None or regle.seuil != seuil:
            regle = RegleFidelite.objects.create(
                seuil=seuil,
                date_entree_vigueur=timezone.now() - timedelta(days=1),
            )

        return Achat.objects.create(
            client=self.client_metier,
            succursale=succursale,
            type_achat=Achat.TypeAchat.PAYANT,
            employe=self.owner,
            promotion=promotion,
            seuil_fidelite_applique=seuil,
            etampes_ajoutees=(
                promotion.nombre_etampes
                if bonus is None
                else promotion.nombre_etampes - bonus
            ),
            dette_remboursee=bonus or 0,
            etampes_bonus=(promotion.nombre_etampes - 1 if bonus is None else bonus),
            etampes_total_attribuees=promotion.nombre_etampes,
            effets_traces=True,
        )

    def test_rapport_proprietaire_reseau(self):
        promotion = self.creer_promotion(3)
        self.creer_achat(promotion, self.a)
        self.creer_achat(promotion, self.b)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
        )
        nombre_achats_attendu = 2
        bonus_attendu = nombre_achats_attendu * (promotion.nombre_etampes - 1)
        assert rapport["total_achats"] == nombre_achats_attendu
        assert rapport["total_bonus"] == bonus_attendu

    def test_rapport_proprietaire_succursale(self):
        promotion = self.creer_promotion(2)
        self.creer_achat(promotion, self.a)
        self.creer_achat(promotion, self.b)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        assert rapport["total_achats"] == 1
        assert rapport["total_bonus"] == 1

    def test_rapport_gerant_interface(self):
        promotion = self.creer_promotion(2, self.a)
        self.creer_achat(promotion, self.a)
        self.django_client.force_login(self.gerant)
        jour = timezone.localdate().isoformat()
        response = self.django_client.get(
            reverse("loyalty:rapport_promotions"),
            {
                "date_debut": jour,
                "date_fin": jour,
            },
        )
        assert response.status_code == HTTPStatus.OK
        assert response.context["rapport"]["total_achats"] == 1

    def test_acces_intersuccursale_refuse(self):
        self.django_client.force_login(self.gerant)
        jour = timezone.localdate().isoformat()
        response = self.django_client.get(
            reverse("loyalty:rapport_promotions"),
            {
                "date_debut": jour,
                "date_fin": jour,
                "succursale": self.b.pk,
            },
        )
        assert response.status_code in (200, 403)
        if response.status_code == HTTPStatus.OK:
            assert response.context["rapport"] is None

    def test_acces_barista_refuse(self):
        self.django_client.force_login(self.barista)
        response = self.django_client.get(
            reverse("loyalty:rapport_promotions"),
        )
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_acces_anonyme_refuse(self):
        response = self.django_client.get(
            reverse("loyalty:rapport_promotions"),
        )
        assert response.status_code == HTTPStatus.FOUND

    def test_promotion_locale(self):
        promotion = self.creer_promotion(2, self.a)
        self.creer_achat(promotion, self.a)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        assert rapport["lignes"][0]["promotion"].succursale == self.a

    def test_promotion_globale_sur_succursale(self):
        promotion = self.creer_promotion(4, None)
        self.creer_achat(promotion, self.a)
        self.creer_achat(promotion, self.b)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        assert rapport["total_achats"] == 1
        assert rapport["total_bonus"] == promotion.nombre_etampes - 1

    def test_promotion_terminee_reste_disponible(self):
        promotion = self.creer_promotion(2)
        promotion.est_terminee = True
        promotion.date_terminaison = timezone.now()
        promotion.save(
            update_fields=[
                "est_terminee",
                "date_terminaison",
            ],
        )
        self.creer_achat(promotion, self.a)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
        )
        assert rapport["total_achats"] == 1

    def test_plusieurs_promotions(self):
        premiere = self.creer_promotion(2, self.a, "Première")
        seconde = self.creer_promotion(4, None, "Seconde")
        self.creer_achat(premiere, self.a)
        self.creer_achat(seconde, self.a)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        nombre_promotions_attendu = 2
        nombre_achats_attendu = 2
        bonus_attendu = premiere.nombre_etampes - 1 + seconde.nombre_etampes - 1
        assert len(rapport["lignes"]) == nombre_promotions_attendu
        assert rapport["total_achats"] == nombre_achats_attendu
        assert rapport["total_bonus"] == bonus_attendu

    def test_achat_annule_exclu(self):
        promotion = self.creer_promotion(3)
        self.creer_achat(promotion, self.a)
        achat_annule = Achat.objects.create(
            client=self.client_metier,
            succursale=self.a,
            type_achat=Achat.TypeAchat.PAYANT,
            employe=self.owner,
            promotion=promotion,
            seuil_fidelite_applique=10,
            etampes_ajoutees=3,
            etampes_bonus=2,
            etampes_total_attribuees=3,
            effets_traces=True,
        )
        Annulation.objects.create(
            achat=achat_annule,
            succursale=self.a,
            gerant=self.owner,
            motif="Test",
        )
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        assert rapport["total_achats"] == 1
        assert rapport["total_bonus"] == promotion.nombre_etampes - 1

    def test_bonus_utilise_pour_dette(self):
        promotion = self.creer_promotion(4)
        bonus_attendu = 3
        achat = self.creer_achat(
            promotion,
            self.a,
            bonus=bonus_attendu,
        )
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        assert achat.dette_remboursee == bonus_attendu
        assert rapport["total_bonus"] == bonus_attendu

    def test_modification_promotion_conserve_historique(self):
        promotion = self.creer_promotion(2)
        achat = self.creer_achat(promotion, self.a)
        modifier_promotion(
            promotion.pk,
            self.owner,
            nombre_etampes=5,
        )
        achat.refresh_from_db()
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
        )
        assert rapport["total_bonus"] == achat.etampes_bonus

    def test_changement_seuil_historique(self):
        promotion = self.creer_promotion(3)
        achat = self.creer_achat(
            promotion,
            self.a,
            seuil=10,
        )
        achat.seuil_fidelite_applique = 10
        achat.save(update_fields=["seuil_fidelite_applique"])
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
        )
        ligne = rapport["lignes"][0]
        assert ligne["cafes_gratuits_estimes"] == Fraction(2, 10)

    def test_frontieres_inclusives(self):
        promotion = self.creer_promotion(2)
        achat = self.creer_achat(promotion, self.a)
        jour = timezone.localdate()
        debut = timezone.make_aware(
            datetime.combine(jour, time.min),
            timezone.get_default_timezone(),
        )
        Achat.objects.filter(pk=achat.pk).update(
            date_achat=debut,
        )
        rapport = generer_rapport_promotions(
            jour,
            jour,
            succursale=self.a,
        )
        assert rapport["total_achats"] == 1

    def test_periode_invalide(self):
        jour = timezone.localdate()
        with pytest.raises(ValueError, match="date de debut doit preceder"):
            generer_rapport_promotions(
                jour,
                jour - timedelta(days=1),
            )

    def test_absence_de_donnees(self):
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
        )
        assert rapport["lignes"] == []
        assert rapport["total_achats"] == 0
        assert rapport["total_bonus"] == 0

    def test_exactitude_totaux(self):
        premiere = self.creer_promotion(2, self.a, "A")
        seconde = self.creer_promotion(4, None, "B")
        self.creer_achat(premiere, self.a, seuil=10)
        self.creer_achat(seconde, self.a, seuil=10)
        jour = timezone.localdate()
        rapport = generer_rapport_promotions(
            jour,
            jour,
        )
        bonus_attendu = premiere.nombre_etampes - 1 + seconde.nombre_etampes - 1
        assert rapport["total_bonus"] == bonus_attendu
        assert rapport["total_estime"] == Fraction(4, 10)


class PostgreSQLConcurrenceTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "Tests PostgreSQL réservés à PostgreSQL.",
            )

        self.a = Succursale.objects.create(
            code="CONCPA",
            nom="Concurrence A",
        )
        self.owner = creer_employe_v3(
            "conc_owner",
            "Proprietaire",
            staff=True,
        )
        self.barista = creer_employe_v3(
            "conc_barista",
            "Barista",
            self.a,
        )
        self.client = Client.objects.create(
            nom="Client concurrence",
        )
        Fidelite.objects.create(client=self.client)
        RegleFidelite.objects.create(
            seuil=10,
            date_entree_vigueur=timezone.now() - timedelta(days=1),
        )

    def executer_parallelement(self, fonction, nombre=2):
        barrier = threading.Barrier(nombre)

        def worker(_index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return fonction()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=nombre) as executor:
            return list(executor.map(worker, range(nombre)))

    def test_achats_simultanes_sur_meme_client(self):
        resultats = self.executer_parallelement(
            lambda: enregistrer_achat_payant(
                self.client,
                employe=self.barista,
                succursale=self.a,
            ),
        )
        fidelite = Fidelite.objects.get(client=self.client)
        nombre_achats_attendu = 2
        assert len(resultats) == nombre_achats_attendu
        assert fidelite.progression == len(resultats)

    def test_attribution_concurrente_promotion(self):
        promotion = Promotion.objects.create(
            nom="Concurrence double",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=2,
            date_debut=timezone.now() - timedelta(minutes=1),
            date_fin=timezone.now() + timedelta(days=1),
            succursale=self.a,
            cree_par=self.owner,
        )
        resultats = self.executer_parallelement(
            lambda: enregistrer_achat_payant(
                self.client,
                employe=self.barista,
                succursale=self.a,
            ),
        )
        fidelite = Fidelite.objects.get(client=self.client)
        assert sum(achat.promotion_id == promotion.pk for achat in resultats) == len(
            resultats,
        )
        assert fidelite.progression == len(resultats) * promotion.nombre_etampes

    def test_generation_concurrente_recompenses(self):
        Promotion.objects.create(
            nom="Concurrence seuil",
            type_promotion=Promotion.TypePromotion.TEMPORAIRE,
            nombre_etampes=10,
            date_debut=timezone.now() - timedelta(minutes=1),
            date_fin=timezone.now() + timedelta(days=1),
            succursale=self.a,
            cree_par=self.owner,
        )
        fidelite = Fidelite.objects.get(client=self.client)
        fidelite.progression = 9
        fidelite.save(update_fields=["progression"])

        resultats = self.executer_parallelement(
            lambda: enregistrer_achat_payant(
                self.client,
                employe=self.barista,
                succursale=self.a,
            ),
        )
        fidelite.refresh_from_db()
        assert sum(achat.recompenses_generees for achat in resultats) == len(resultats)
        assert fidelite.recompenses == len(resultats)

    def test_annulation_concurrente_refusee(self):
        achat = enregistrer_achat_payant(
            self.client,
            employe=self.barista,
            succursale=self.a,
        )

        def annuler():
            try:
                return annuler_achat_payant(
                    achat.pk,
                    self.owner,
                    "Concurrence",
                )
            except ValueError as erreur:
                return erreur

        resultats = self.executer_parallelement(
            annuler,
        )
        succes = sum(not isinstance(resultat, ValueError) for resultat in resultats)
        erreurs = [
            resultat for resultat in resultats if isinstance(resultat, ValueError)
        ]
        assert succes == 1
        assert len(erreurs) == 1
        assert "deja ete annule" in str(erreurs[0])

    def test_contrainte_nombre_etampes_promotion(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Promotion.objects.create(
                nom="Invalide",
                type_promotion=Promotion.TypePromotion.TEMPORAIRE,
                nombre_etampes=1,
                date_debut=timezone.now() - timedelta(days=1),
                date_fin=timezone.now() + timedelta(days=1),
                succursale=self.a,
                cree_par=self.owner,
            )

    def test_frontieres_timezone_promotions(self):
        fuseau = ZoneInfo("America/Toronto")
        mardi = timezone.localtime(
            timezone.now(),
            fuseau,
        )
        promotion = Promotion.objects.create(
            nom="Mardi concurrence",
            type_promotion=Promotion.TypePromotion.RECURRENTE,
            nombre_etampes=2,
            date_debut=mardi - timedelta(days=1),
            jour_semaine=1,
            succursale=self.a,
            cree_par=self.owner,
        )
        assert promotion.pk is not None


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class HealthCheckTests(TestCase):
    def test_healthcheck_ne_passe_pas_par_atomic_requests(self):
        assert "default" in getattr(healthcheck, "_non_atomic_requests", set())

    def test_healthcheck_sain(self):
        response = self.client.get(
            "/health/",
            headers={"host": "localhost"},
        )
        assert response.status_code == HTTPStatus.OK
        assert response.json() == {"status": "healthy"}

    @patch(
        "config.urls.connection.cursor",
        side_effect=DatabaseError("base indisponible"),
    )
    def test_healthcheck_base_indisponible(self, cursor):
        response = self.client.get(
            "/health/",
            headers={"host": "localhost"},
        )
        assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
        assert json.loads(response.content) == {"status": "unhealthy"}


class MigrationHistoriqueV4V5Tests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest(
                "Migration V4->V5 testée sur PostgreSQL uniquement.",
            )

    def test_migration_historique_initialise_sans_bonus_invente(self):
        executor = MigrationExecutor(connection)
        executor.migrate(
            [
                ("loyalty", "0016_rendre_succursale_obligatoire"),
            ],
        )

        apps = executor.loader.project_state(
            [("loyalty", "0016_rendre_succursale_obligatoire")],
        ).apps
        Succursale = apps.get_model("loyalty", "Succursale")
        Client = apps.get_model("loyalty", "Client")
        Achat = apps.get_model("loyalty", "Achat")

        succursale = Succursale.objects.create(
            nom="Historique",
            code="HIST",
        )
        client = Client.objects.create(
            nom="Ancien client",
        )
        etampes_ajoutees_historiques = 2
        dette_remboursee_historique = 1
        etampes_totales_historiques = (
            etampes_ajoutees_historiques + dette_remboursee_historique
        )
        achat = Achat.objects.create(
            client=client,
            succursale=succursale,
            type_achat="PAYANT",
            effets_traces=True,
            etampes_ajoutees=etampes_ajoutees_historiques,
            dette_remboursee=dette_remboursee_historique,
        )

        executor = MigrationExecutor(connection)
        executor.migrate(
            [
                (
                    "loyalty",
                    "0017_achat_etampes_bonus_achat_etampes_total_attribuees_and_more",
                ),
            ],
        )

        apps = executor.loader.project_state(
            [
                (
                    "loyalty",
                    "0017_achat_etampes_bonus_achat_etampes_total_attribuees_and_more",
                ),
            ],
        ).apps
        Achat = apps.get_model("loyalty", "Achat")
        achat = Achat.objects.get(pk=achat.pk)

        assert achat.etampes_bonus == 0
        assert achat.etampes_total_attribuees == etampes_totales_historiques
