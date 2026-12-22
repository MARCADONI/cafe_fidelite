from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import transaction
from django.utils import timezone

from cafe_fidelite.loyalty.models import Achat
from cafe_fidelite.loyalty.models import AffectationSuccursale
from cafe_fidelite.loyalty.models import Client
from cafe_fidelite.loyalty.models import EmissionCarte
from cafe_fidelite.loyalty.models import Fidelite
from cafe_fidelite.loyalty.models import MouvementFidelite
from cafe_fidelite.loyalty.models import RegleFidelite
from cafe_fidelite.loyalty.models import Succursale
from cafe_fidelite.loyalty.services import emettre_carte_prepayee
from cafe_fidelite.loyalty.services import enregistrer_achat_payant
from cafe_fidelite.loyalty.services import obtenir_regle_fidelite
from cafe_fidelite.loyalty.services import utiliser_carte_prepayee
from cafe_fidelite.loyalty.services import utiliser_recompense


class Command(BaseCommand):
    help = "Initialise les donnees de demonstration V3"

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        groupes = self._creer_groupes()
        succursales = self._creer_succursales()
        employes = self._creer_employes(user_model, groupes)
        self._creer_affectations(employes, succursales)
        regle = self._assurer_regle_fidelite(employes["proprietaire"])
        clients = self._creer_clients()
        maintenant = timezone.now()
        self._creer_transactions(
            clients,
            employes,
            succursales,
            regle,
            maintenant,
        )
        self._afficher_resultats()

    @staticmethod
    def _creer_groupes():
        return {
            nom: Group.objects.get_or_create(name=nom)[0]
            for nom in ("Barista", "Gerant", "Proprietaire")
        }

    def _creer_succursales(self):
        cafe1, _ = Succursale.objects.get_or_create(
            code="CAFE01",
            defaults={
                "nom": "Cafe principal",
                "adresse": "Chicoutimi",
                "active": True,
            },
        )
        cafe2, _ = Succursale.objects.get_or_create(
            code="CAFE02",
            defaults={
                "nom": "Cafe secondaire",
                "adresse": "Jonquiere",
                "active": True,
            },
        )

        if not cafe1.active or not cafe2.active:
            msg = "Les deux succursales doivent etre actives."
            raise CommandError(msg)

        self.stdout.write(self.style.SUCCESS("Succursales disponibles."))
        return {"cafe1": cafe1, "cafe2": cafe2}

    @staticmethod
    def _creer_employe(user_model, username, password, groupe, *, staff=False):
        utilisateur, _ = user_model.objects.get_or_create(
            username=username,
            defaults={"email": f"{username}@example.com"},
        )

        if utilisateur.is_superuser:
            msg = f"{username} est un superutilisateur."
            raise CommandError(msg)

        utilisateur.set_password(password)
        utilisateur.is_active = True
        utilisateur.is_staff = staff
        utilisateur.save()
        utilisateur.groups.set([groupe])
        utilisateur.user_permissions.clear()
        return utilisateur

    def _creer_employes(self, user_model, groupes):
        return {
            "barista": self._creer_employe(
                user_model,
                "barista_demo",
                "BaristaDemo2026!",
                groupes["Barista"],
            ),
            "gerant1": self._creer_employe(
                user_model,
                "gerant_demo",
                "GerantDemo2026!",
                groupes["Gerant"],
            ),
            "gerant2": self._creer_employe(
                user_model,
                "gerant2_demo",
                "Gerant2Demo2026!",
                groupes["Gerant"],
            ),
            "proprietaire": self._creer_employe(
                user_model,
                "proprietaire_demo",
                "ProprietaireDemo2026!",
                groupes["Proprietaire"],
                staff=True,
            ),
        }

    def _creer_affectations(self, employes, succursales):
        gerant1 = employes["gerant1"]
        gerant2 = employes["gerant2"]
        cafe1 = succursales["cafe1"]
        cafe2 = succursales["cafe2"]
        AffectationSuccursale.objects.filter(
            employe=gerant1,
        ).exclude(
            succursale=cafe1,
        ).update(active=False)
        AffectationSuccursale.objects.filter(
            employe=gerant2,
        ).exclude(
            succursale=cafe2,
        ).update(active=False)

        affectations = [
            (employes["barista"], cafe1),
            (employes["barista"], cafe2),
            (gerant1, cafe1),
            (gerant2, cafe2),
        ]
        for employe, succursale in affectations:
            AffectationSuccursale.objects.update_or_create(
                employe=employe,
                succursale=succursale,
                defaults={"active": True},
            )

        self.stdout.write(
            self.style.SUCCESS("Employes et affectations crees."),
        )

    @staticmethod
    def _assurer_regle_fidelite(proprietaire):
        maintenant = timezone.now()
        if not RegleFidelite.objects.filter(
            date_entree_vigueur__lte=maintenant,
        ).exists():
            RegleFidelite.objects.create(
                seuil=10,
                date_entree_vigueur=maintenant - timedelta(days=30),
                cree_par=proprietaire,
            )
        return obtenir_regle_fidelite()

    @staticmethod
    def _creer_clients():
        clients = {
            "alice": Client.objects.get_or_create(
                telephone="4185550101",
                defaults={
                    "nom": "Alice Demo V3",
                    "courriel": "alice.v3@example.com",
                },
            ),
            "jean": Client.objects.get_or_create(
                telephone="4185550102",
                defaults={
                    "nom": "Jean Demo V3",
                    "courriel": "jean.v3@example.com",
                },
            ),
            "sophie": Client.objects.get_or_create(
                telephone="4185550103",
                defaults={
                    "nom": "Sophie Demo V3",
                    "courriel": "sophie.v3@example.com",
                },
            ),
        }
        for client, _ in clients.values():
            Fidelite.objects.get_or_create(client=client)
        return clients

    @staticmethod
    def _dater_achat(achat, jours, maintenant):
        date_achat = maintenant - timedelta(days=jours)
        Achat.objects.filter(pk=achat.pk).update(date_achat=date_achat)
        MouvementFidelite.objects.filter(achat=achat).update(
            date_mouvement=date_achat,
        )

    def _creer_transactions(
        self,
        clients,
        employes,
        succursales,
        regle,
        maintenant,
    ):
        client1, nouveau1 = clients["alice"]
        client2, nouveau2 = clients["jean"]
        client3, nouveau3 = clients["sophie"]
        cafe1 = succursales["cafe1"]
        cafe2 = succursales["cafe2"]
        barista = employes["barista"]

        if nouveau1:
            for index in range(min(regle.seuil, 100)):
                succursale = cafe1 if index % 2 == 0 else cafe2
                achat = enregistrer_achat_payant(
                    client1,
                    employe=barista,
                    succursale=succursale,
                )
                self._dater_achat(achat, 5 - min(index, 4), maintenant)

            fidelite = Fidelite.objects.get(client=client1)
            if fidelite.recompenses > 0:
                achat = utiliser_recompense(
                    client1,
                    employe=barista,
                    succursale=cafe2,
                )
                self._dater_achat(achat, 0, maintenant)

        if nouveau2:
            carte = emettre_carte_prepayee(
                client2,
                employe=barista,
                succursale=cafe1,
            )
            date_emission = maintenant - timedelta(days=4)
            type(carte).objects.filter(pk=carte.pk).update(
                date_emission=date_emission,
            )
            EmissionCarte.objects.filter(carte=carte).update(
                date_emission=date_emission,
            )
            for jours in (3, 2, 1):
                achat = utiliser_carte_prepayee(
                    carte,
                    employe=barista,
                    succursale=cafe2,
                )
                self._dater_achat(achat, jours, maintenant)

        if nouveau3:
            for succursale, jours in (
                (cafe1, 3),
                (cafe1, 2),
                (cafe2, 1),
            ):
                achat = enregistrer_achat_payant(
                    client3,
                    employe=barista,
                    succursale=succursale,
                )
                self._dater_achat(achat, jours, maintenant)

    def _afficher_resultats(self):
        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS("Donnees de demonstration V3 initialisees."),
        )
        self.stdout.write(f"Succursales : {Succursale.objects.count()}")
        self.stdout.write(f"Clients : {Client.objects.count()}")
        self.stdout.write(f"Achats : {Achat.objects.count()}")
        self.stdout.write(f"Emissions : {EmissionCarte.objects.count()}")
        self.stdout.write("")
        self.stdout.write("Comptes de demonstration :")
        for username in (
            "barista_demo",
            "gerant_demo",
            "gerant2_demo",
            "proprietaire_demo",
        ):
            self.stdout.write(username)
