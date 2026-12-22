from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import NOMBRE_CAFES_CARTE_PREPAYEE
from .models import Achat
from .models import Annulation
from .models import CartePrepayee
from .models import Client
from .models import EmissionCarte
from .models import Fidelite
from .models import FusionClient
from .models import JournalAudit
from .models import MouvementFidelite
from .models import RegleFidelite
from .services_promotions import obtenir_promotion_applicable
from .services_succursales import est_proprietaire
from .services_succursales import obtenir_succursale_active
from .services_succursales import verifier_acces_succursale
from .services_succursales import verifier_permission_annulation

NOMBRE_COMPTES_A_FUSIONNER = 2


@transaction.atomic
def enregistrer_achat_payant(
    client,
    employe=None,
    succursale=None,
):
    """
    Enregistre un achat payant et memorise
    ses effets sur les compteurs de fidelite.
    """

    # Determiner et verifier la succursale

    if succursale is None:
        succursale = obtenir_succursale_active(
            employe,
        )
    else:
        succursale = verifier_acces_succursale(
            employe,
            succursale,
        )
    client = Client.objects.select_for_update().get(
        pk=client.pk,
    )

    verifier_client_actif(client)

    if client.est_anonymise or client.est_fusionne:
        msg = "Ce client ne peut plus effectuer d'achats."
        raise ValueError(
            msg,
        )

    if employe is not None and not employe.is_authenticated:
        msg = "Employe non authentifie."
        raise ValueError(msg)

    date_operation = timezone.now()

    regle = obtenir_regle_fidelite(
        date_operation,
    )
    seuil = regle.seuil

    fidelite, _ = Fidelite.objects.get_or_create(
        client=client,
    )

    fidelite = Fidelite.objects.select_for_update().get(pk=fidelite.pk)

    promotion = obtenir_promotion_applicable(
        succursale,
        date_operation=date_operation,
    )

    etampes_total = promotion.nombre_etampes if promotion is not None else 1
    etampes_bonus = promotion.nombre_etampes - 1 if promotion is not None else 0

    dette_remboursee = min(
        fidelite.dette_etampes,
        etampes_total,
    )
    fidelite.dette_etampes -= dette_remboursee

    etampes_ajoutees = etampes_total - dette_remboursee
    fidelite.progression += etampes_ajoutees

    recompenses_generees = 0

    while fidelite.progression >= seuil:
        fidelite.progression -= seuil
        fidelite.recompenses += 1
        recompenses_generees += 1

    achat = Achat.objects.create(
        client=client,
        succursale=succursale,
        type_achat=Achat.TypeAchat.PAYANT,
        employe=employe,
        promotion=promotion,
        seuil_fidelite_applique=seuil,
        etampes_ajoutees=etampes_ajoutees,
        dette_remboursee=dette_remboursee,
        recompenses_generees=recompenses_generees,
        effets_traces=True,
        etampes_bonus=etampes_bonus,
        etampes_total_attribuees=etampes_total,
    )

    if dette_remboursee:
        MouvementFidelite.objects.create(
            client=client,
            achat=achat,
            type_mouvement=(MouvementFidelite.TypeMouvement.ACHAT),
            variation_dette=-dette_remboursee,
        )

    if etampes_ajoutees:
        MouvementFidelite.objects.create(
            client=client,
            achat=achat,
            type_mouvement=(MouvementFidelite.TypeMouvement.ACHAT),
            variation_etampes=etampes_ajoutees,
        )

    if recompenses_generees:
        MouvementFidelite.objects.create(
            client=client,
            achat=achat,
            type_mouvement=(MouvementFidelite.TypeMouvement.CONVERSION),
            variation_etampes=(-recompenses_generees * seuil),
            variation_recompenses=recompenses_generees,
        )

    fidelite.save(
        update_fields=[
            "progression",
            "recompenses",
            "dette_etampes",
        ],
    )

    return achat


@transaction.atomic
def utiliser_recompense(
    client,
    employe=None,
    succursale=None,
):
    """
    Utilise une recompense pour offrir
    un cafe gratuit au client.

    Conserve l'achat et le mouvement
    dans l'historique.
    """
    # Determiner et verifier la succursale

    if succursale is None:
        succursale = obtenir_succursale_active(
            employe,
        )
    else:
        succursale = verifier_acces_succursale(
            employe,
            succursale,
        )
    client = Client.objects.select_for_update().get(
        pk=client.pk,
    )

    verifier_client_actif(client)

    if client.est_anonymise or client.est_fusionne:
        msg = "Ce client ne peut plus effectuer d'operations."
        raise ValueError(
            msg,
        )

    if employe is not None and not employe.is_authenticated:
        msg = "L'employe doit etre authentifie."
        raise ValueError(
            msg,
        )

    fidelite = Fidelite.objects.select_for_update().get(client=client)

    if fidelite.recompenses < 1:
        msg = "Le client ne possede aucune recompense."
        raise ValueError(
            msg,
        )

    fidelite.recompenses -= 1
    fidelite.save(update_fields=["recompenses"])

    achat = Achat.objects.create(
        client=client,
        succursale=succursale,
        type_achat=Achat.TypeAchat.GRATUIT_FIDELITE,
        employe=employe,
        effets_traces=True,
    )

    MouvementFidelite.objects.create(
        client=client,
        achat=achat,
        type_mouvement=(MouvementFidelite.TypeMouvement.UTILISATION),
        variation_recompenses=-1,
        commentaire="Utilisation d'une recompense",
    )

    return achat


@transaction.atomic
def emettre_carte_prepayee(
    client,
    employe=None,
    succursale=None,
):
    """
    Emet une carte prepayee de 11 cafes
    et conserve la transaction de vente.
    """

    if succursale is None:
        succursale = obtenir_succursale_active(
            employe,
        )
    else:
        succursale = verifier_acces_succursale(
            employe,
            succursale,
        )

    client = Client.objects.select_for_update().get(
        pk=client.pk,
    )

    verifier_client_actif(client)

    if client.est_anonymise or client.est_fusionne:
        msg = "Ce client ne peut plus recevoir de carte."
        raise ValueError(
            msg,
        )

    if employe is not None and not employe.is_authenticated:
        msg = "Employe non authentifie."
        raise ValueError(
            msg,
        )

    carte = CartePrepayee.objects.create(
        client=client,
        cafes_restants=11,
        active=True,
        est_annulee=False,
        est_cloturee=False,
    )

    EmissionCarte.objects.create(
        carte=carte,
        succursale=succursale,
        employe=employe,
        date_emission=carte.date_emission,
        annulee=False,
    )

    return carte


@transaction.atomic
@transaction.atomic
def utiliser_carte_prepayee(
    carte,
    employe=None,
    succursale=None,
):
    """
    Consomme un cafe sur une carte prepayee
    dans une succursale autorisee.
    """

    # Verifier la succursale

    if succursale is None:
        succursale = obtenir_succursale_active(
            employe,
        )
    else:
        succursale = verifier_acces_succursale(
            employe,
            succursale,
        )

    # Verrouiller la carte

    carte = CartePrepayee.objects.select_for_update().get(
        pk=carte.pk,
    )

    verifier_client_actif(carte.client)

    # Decrementer le solde

    lignes_modifiees = CartePrepayee.objects.filter(
        pk=carte.pk,
        active=True,
        est_annulee=False,
        est_cloturee=False,
        cafes_restants__gt=0,
        client__est_anonymise=False,
        client__est_fusionne=False,
    ).update(
        cafes_restants=F("cafes_restants") - 1,
    )

    if lignes_modifiees != 1:
        msg = "Carte inactive, invalide ou sans credit."
        raise ValueError(
            msg,
        )

    # Enregistrer la consommation

    return Achat.objects.create(
        client=carte.client,
        succursale=succursale,
        type_achat=Achat.TypeAchat.PREPAYE,
        carte_prepayee=carte,
        employe=employe,
        effets_traces=True,
    )


def obtenir_regle_fidelite(date_operation=None):
    """
    Retourne la regle de fidelite applicable
    a la date de l'operation.
    """

    if date_operation is None:
        date_operation = timezone.now()

    regle = (
        RegleFidelite.objects.filter(
            date_entree_vigueur__lte=date_operation,
        )
        .order_by("-date_entree_vigueur")
        .first()
    )

    if regle is None:
        msg = (
            "Aucune regle de fidelite applicable. Verifiez la migration des donnees v2."
        )
        raise ValueError(
            msg,
        )

    return regle


@transaction.atomic
def programmer_regle_fidelite(
    seuil,
    date_entree_vigueur,
    gerant,
):
    """
    Programme une nouvelle regle globale
    de fidelite pour toutes les succursales.

    Operation reservee au proprietaire.
    """

    # 1. Verifier les permissions

    if not est_proprietaire(gerant):
        msg = "Seul le proprietaire peut modifier les regles de fidelite."
        raise PermissionDenied(
            msg,
        )

    # 2. Verifier le seuil

    if seuil < 1:
        msg = "Le seuil doit etre superieur a zero."
        raise ValueError(
            msg,
        )

    # 3. Verifier le fuseau horaire

    if timezone.is_naive(date_entree_vigueur):
        msg = "La date doit inclure un fuseau horaire."
        raise ValueError(
            msg,
        )

    # 4. Verifier la date d'entree en vigueur

    if date_entree_vigueur <= timezone.now():
        msg = "La date d'entree en vigueur doit etre future."
        raise ValueError(
            msg,
        )

    # 5. Creer la nouvelle regle

    regle = RegleFidelite.objects.create(
        seuil=seuil,
        date_entree_vigueur=date_entree_vigueur,
        cree_par=gerant,
    )

    # 6. Journaliser l'operation globale

    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=None,
        action=JournalAudit.TypeAction.REGLE_FIDELITE,
        objet_id=regle.pk,
        description=(
            f"Nouveau seuil de fidelite : {seuil} etampes. "
            f"Entree en vigueur : {date_entree_vigueur}."
        ),
    )

    return regle


@transaction.atomic
def annuler_achat_payant(achat_id, gerant, motif):
    """
    Annule un achat payant v2 sans
    recompense generee.

    Enregistre un mouvement compensatoire.
    """

    if not motif or not motif.strip():
        msg = "Le motif est obligatoire."
        raise ValueError(
            msg,
        )

    achat = Achat.objects.select_for_update().get(pk=achat_id)

    verifier_permission_annulation(
        gerant,
        achat.succursale,
    )

    if achat.type_achat != Achat.TypeAchat.PAYANT:
        msg = "Cet achat n'est pas un achat payant."
        raise ValueError(
            msg,
        )

    if not achat.effets_traces:
        msg = "Impossible d'annuler automatiquement cet achat historique v1."
        raise ValueError(
            msg,
        )

    if Annulation.objects.filter(achat=achat).exists():
        msg = "Cet achat a deja ete annule."
        raise ValueError(
            msg,
        )

    fidelite = Fidelite.objects.select_for_update().get(client=achat.client)

    variation_etampes, variation_dette = appliquer_correction_achat_simple(
        fidelite,
        achat,
    )

    fidelite.save(
        update_fields=[
            "progression",
            "recompenses",
            "dette_etampes",
        ],
    )

    annulation = Annulation.objects.create(
        achat=achat,
        succursale=achat.succursale,
        gerant=gerant,
        motif=motif.strip(),
    )

    MouvementFidelite.objects.create(
        client=achat.client,
        achat=achat,
        annulation=annulation,
        type_mouvement=(MouvementFidelite.TypeMouvement.ANNULATION),
        variation_etampes=variation_etampes,
        variation_dette=variation_dette,
        commentaire="Correction d'un achat payant",
    )

    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=annulation.succursale,
        action=JournalAudit.TypeAction.ANNULATION_ACHAT,
        objet_id=achat.pk,
        description=(f"Annulation de l'achat #{achat.pk}. Motif : {motif.strip()}"),
    )

    return annulation


def retirer_etampes_avec_dette(fidelite, quantite):
    """
    Retire des etampes du solde disponible.

    Si le solde est insuffisant, la difference
    devient une dette d'etampes.
    """

    if quantite < 0:
        msg = "La quantite doit etre positive."
        raise ValueError(
            msg,
        )

    etampes_disponibles = fidelite.progression

    etampes_retirees = min(
        etampes_disponibles,
        quantite,
    )

    fidelite.progression -= etampes_retirees

    manque = quantite - etampes_retirees

    if manque > 0:
        fidelite.dette_etampes += manque


def appliquer_correction_achat_simple(fidelite, achat):
    """
    Annule les effets d'un achat payant v2.

    Si une recompense generee est disponible,
    elle est reconvertie en etampes.

    Si elle a deja ete consommee, on conserve
    la consommation et on cree uniquement la
    dette correspondant a l'achat annule.
    """

    variation_etampes = 0
    variation_dette = 0

    # 1. Traiter les recompenses generees
    if achat.recompenses_generees > 0:
        seuil = achat.seuil_fidelite_applique

        if not seuil or seuil < 1:
            msg = "Seuil de fidelite invalide."
            raise ValueError(
                msg,
            )

        disponibles = min(
            fidelite.recompenses,
            achat.recompenses_generees,
        )

        # Seules les recompenses encore disponibles
        # peuvent etre reconverties en etampes.
        fidelite.recompenses -= disponibles

        etampes_restituees = disponibles * seuil

        fidelite.progression += etampes_restituees
        variation_etampes += etampes_restituees

        # Les recompenses deja consommees ne sont
        # pas reconverties : elles restent dans
        # l'historique des consommations.

    # 2. Annuler un remboursement de dette
    if achat.dette_remboursee > 0:
        fidelite.dette_etampes += achat.dette_remboursee
        variation_dette += achat.dette_remboursee

    # 3. Retirer l'etampage de l'achat annule
    if achat.etampes_ajoutees > 0:
        disponibles = min(
            fidelite.progression,
            achat.etampes_ajoutees,
        )

        fidelite.progression -= disponibles
        variation_etampes -= disponibles

        manque = achat.etampes_ajoutees - disponibles

        if manque > 0:
            fidelite.dette_etampes += manque
            variation_dette += manque

    return variation_etampes, variation_dette


@transaction.atomic
def annuler_utilisation_recompense(
    achat_id,
    gerant,
    motif,
):
    """
    Annule l'utilisation d'une recompense
    et restitue une recompense au client.
    """

    if not motif or not motif.strip():
        msg = "Le motif d'annulation est obligatoire."
        raise ValueError(
            msg,
        )

    achat = Achat.objects.select_for_update().get(pk=achat_id)

    verifier_permission_annulation(
        gerant,
        achat.succursale,
    )

    if achat.type_achat != Achat.TypeAchat.GRATUIT_FIDELITE:
        msg = "Cet achat n'est pas un cafe gratuit."
        raise ValueError(
            msg,
        )

    if not achat.effets_traces:
        msg = "Cette transaction historique necessite une verification specifique."
        raise ValueError(
            msg,
        )

    if Annulation.objects.filter(achat=achat).exists():
        msg = "Cette transaction a deja ete annulee."
        raise ValueError(
            msg,
        )

    fidelite = Fidelite.objects.select_for_update().get(client=achat.client)

    fidelite.recompenses += 1
    fidelite.save(update_fields=["recompenses"])

    annulation = Annulation.objects.create(
        achat=achat,
        succursale=achat.succursale,
        gerant=gerant,
        motif=motif.strip(),
    )

    MouvementFidelite.objects.create(
        client=achat.client,
        achat=achat,
        annulation=annulation,
        type_mouvement=(MouvementFidelite.TypeMouvement.ANNULATION),
        variation_recompenses=1,
        commentaire="Annulation d'un cafe gratuit",
    )

    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=annulation.succursale,
        action=JournalAudit.TypeAction.ANNULATION_RECOMPENSE,
        objet_id=achat.pk,
        description=(f"Annulation de la recompense utilisee dans l'achat #{achat.pk}."),
    )

    return annulation


@transaction.atomic
def annuler_utilisation_carte(
    achat_id,
    gerant,
    motif,
):
    """
    Annule un cafe consomme sur une carte
    et restitue un credit.
    """

    if not motif or not motif.strip():
        msg = "Le motif est obligatoire."
        raise ValueError(
            msg,
        )

    achat = Achat.objects.select_for_update().get(pk=achat_id)
    verifier_permission_annulation(
        gerant,
        achat.succursale,
    )

    if achat.type_achat != Achat.TypeAchat.PREPAYE:
        msg = "Cet achat n'est pas un cafe prepaye."
        raise ValueError(
            msg,
        )

    if not achat.effets_traces:
        msg = "Cette transaction historique necessite une verification specifique."
        raise ValueError(
            msg,
        )

    if Annulation.objects.filter(achat=achat).exists():
        msg = "Cette consommation a deja ete annulee."
        raise ValueError(
            msg,
        )

    carte = CartePrepayee.objects.select_for_update().get(pk=achat.carte_prepayee_id)

    if carte.est_annulee or carte.est_cloturee:
        msg = "Impossible de restituer le credit sur une carte annulee ou cloturee."
        raise ValueError(
            msg,
        )

    carte.cafes_restants = F("cafes_restants") + 1
    carte.active = True

    carte.save(
        update_fields=[
            "cafes_restants",
            "active",
        ],
    )

    # Enregistrer l'annulation
    annulation = Annulation.objects.create(
        achat=achat,
        succursale=achat.succursale,
        gerant=gerant,
        motif=motif.strip(),
    )

    # Conserver une trace dans le journal d'audit
    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=annulation.succursale,
        action=JournalAudit.TypeAction.ANNULATION_CARTE,
        objet_id=achat.pk,
        description=(
            f"Annulation de la consommation prépayée "
            f"#{achat.pk}, carte #{carte.pk}. "
            f"Motif : {motif.strip()}"
        ),
    )

    return annulation


@transaction.atomic
def annuler_vente_carte(
    emission_id,
    gerant,
    motif,
):
    """
    Annule la vente d'une carte prepayee
    uniquement si aucun cafe n'a ete consomme.
    """

    if not motif or not motif.strip():
        msg = "Le motif est obligatoire."
        raise ValueError(
            msg,
        )

    emission = EmissionCarte.objects.select_for_update().get(pk=emission_id)

    verifier_permission_annulation(
        gerant,
        emission.succursale,
    )

    if emission.annulee:
        msg = "Cette vente est deja annulee."
        raise ValueError(
            msg,
        )

    carte = CartePrepayee.objects.select_for_update().get(pk=emission.carte_id)

    if carte.est_annulee or carte.est_cloturee:
        msg = "Cette carte n'est plus annulable."
        raise ValueError(
            msg,
        )

    # Toute consommation historique ou actuelle
    # doit etre examinee avant d'annuler la vente.
    if Achat.objects.filter(
        carte_prepayee=carte,
        type_achat=Achat.TypeAchat.PREPAYE,
    ).exists():
        msg = "Cette carte possede un historique de consommation."
        raise ValueError(
            msg,
        )

    if carte.cafes_restants != NOMBRE_CAFES_CARTE_PREPAYEE:
        msg = "Le solde de la carte est different du solde initial."
        raise ValueError(
            msg,
        )

    if Annulation.objects.filter(
        emission_carte=emission,
    ).exists():
        msg = "Cette vente a deja ete annulee."
        raise ValueError(
            msg,
        )

    carte.est_annulee = True
    carte.active = False

    carte.save(
        update_fields=[
            "est_annulee",
            "active",
        ],
    )

    emission.annulee = True
    emission.save(update_fields=["annulee"])

    annulation = Annulation.objects.create(
        emission_carte=emission,
        succursale=emission.succursale,
        gerant=gerant,
        motif=motif.strip(),
    )

    # Enregistrer une seule trace de l'annulation
    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=annulation.succursale,
        action=JournalAudit.TypeAction.ANNULATION_CARTE,
        objet_id=emission.pk,
        description=(
            f"Annulation de la vente de la carte #{carte.pk}. "
            f"Émission #{emission.pk}. "
            f"Motif : {motif.strip()}"
        ),
    )

    return annulation


def verifier_client_actif(client):
    """
    Verifie qu'un compte client peut encore
    recevoir des operations.
    """

    if client.est_fusionne:
        msg = "Ce compte a ete fusionne. Utilisez le compte principal."
        raise ValueError(
            msg,
        )

    if client.est_anonymise:
        msg = "Ce compte a ete anonymise."
        raise ValueError(
            msg,
        )

    return True


@transaction.atomic
def fusionner_clients(
    client_principal_id,
    client_secondaire_id,
    gerant,
):
    """
    Fusionne deux comptes clients.

    - Le compte principal est conserve.
    - Le compte secondaire est marque comme fusionne.
    - Les soldes de fidelite sont regroupes.
    - Les cartes prepayees sont transferees.
    - Les achats historiques restent attribues
      au compte d'origine.
    - Les mouvements de fusion sont enregistres.
    """

    # 1. Verifier les permissions du proprietaire
    if not est_proprietaire(gerant):
        msg = "Seul le proprietaire peut fusionner des comptes clients."
        raise PermissionDenied(
            msg,
        )

    # 2. Empecher la fusion avec soi-meme
    if client_principal_id == client_secondaire_id:
        msg = "Impossible de fusionner un client avec lui-meme."
        raise ValueError(
            msg,
        )

    # 3. Recuperer et verrouiller les clients
    # dans un ordre stable
    clients = {
        client.pk: client
        for client in (
            Client.objects.select_for_update()
            .filter(
                pk__in=[
                    client_principal_id,
                    client_secondaire_id,
                ],
            )
            .order_by("pk")
        )
    }

    if len(clients) != NOMBRE_COMPTES_A_FUSIONNER:
        msg = "Un des comptes clients est introuvable."
        raise ValueError(
            msg,
        )

    principal = clients[client_principal_id]
    secondaire = clients[client_secondaire_id]

    # 4. Verifier l'etat des comptes
    if principal.est_fusionne or secondaire.est_fusionne:
        msg = "Un des comptes est deja fusionne."
        raise ValueError(
            msg,
        )

    if principal.est_anonymise or secondaire.est_anonymise:
        msg = "Impossible de fusionner un compte anonymise."
        raise ValueError(
            msg,
        )

    # 5. Recuperer et verrouiller les soldes
    fidelites = {
        fidelite.client_id: fidelite
        for fidelite in (
            Fidelite.objects.select_for_update()
            .filter(
                client_id__in=[
                    principal.pk,
                    secondaire.pk,
                ],
            )
            .order_by("client_id")
        )
    }

    if len(fidelites) != NOMBRE_COMPTES_A_FUSIONNER:
        msg = "Un des comptes ne possede pas de solde de fidelite."
        raise ValueError(
            msg,
        )

    fidelite_principale = fidelites[principal.pk]
    fidelite_secondaire = fidelites[secondaire.pk]

    # 6. Memoriser les soldes avant la fusion
    etampes_transferees = fidelite_secondaire.progression

    recompenses_transferees = fidelite_secondaire.recompenses

    dette_transferee = fidelite_secondaire.dette_etampes

    # 7. Regrouper les soldes de fidelite
    fidelite_principale.progression += etampes_transferees

    fidelite_principale.recompenses += recompenses_transferees

    fidelite_principale.dette_etampes += dette_transferee

    fidelite_principale.save(
        update_fields=[
            "progression",
            "recompenses",
            "dette_etampes",
        ],
    )

    # 8. Remettre le solde secondaire a zero
    fidelite_secondaire.progression = 0
    fidelite_secondaire.recompenses = 0
    fidelite_secondaire.dette_etampes = 0

    fidelite_secondaire.save(
        update_fields=[
            "progression",
            "recompenses",
            "dette_etampes",
        ],
    )

    # 9. Transferer les cartes prepayees
    CartePrepayee.objects.filter(
        client=secondaire,
    ).update(
        client=principal,
    )

    # 10. Marquer le compte secondaire
    # comme fusionne
    secondaire.est_fusionne = True
    secondaire.fusionne_vers = principal

    secondaire.save(
        update_fields=[
            "est_fusionne",
            "fusionne_vers",
        ],
    )

    # 11. Enregistrer la fusion UNE SEULE FOIS
    fusion = FusionClient.objects.create(
        client_principal=principal,
        client_secondaire=secondaire,
        gerant=gerant,
    )

    # 12. Enregistrer le mouvement sortant
    # du compte secondaire
    MouvementFidelite.objects.create(
        client=secondaire,
        type_mouvement=(MouvementFidelite.TypeMouvement.FUSION),
        variation_etampes=-etampes_transferees,
        variation_recompenses=-recompenses_transferees,
        variation_dette=-dette_transferee,
        commentaire=(f"Fusion #{fusion.pk} : transfert vers le client #{principal.pk}"),
    )

    # 13. Enregistrer le mouvement entrant
    # sur le compte principal
    MouvementFidelite.objects.create(
        client=principal,
        type_mouvement=(MouvementFidelite.TypeMouvement.FUSION),
        variation_etampes=etampes_transferees,
        variation_recompenses=recompenses_transferees,
        variation_dette=dette_transferee,
        commentaire=(
            f"Fusion #{fusion.pk} : transfert depuis le client #{secondaire.pk}"
        ),
    )

    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=None,
        action=JournalAudit.TypeAction.FUSION,
        objet_id=fusion.pk,
        description=(
            f"Fusion du client #{secondaire.pk} vers le client #{principal.pk}"
        ),
    )

    # 14. Retourner l'enregistrement de fusion
    return fusion


@transaction.atomic
def anonymiser_client(client_id, gerant):
    """
    Anonymise les informations personnelles
    d'un client sans supprimer ses achats.
    """

    # 1. Verifier les permissions
    if not est_proprietaire(gerant):
        msg = "Seul le proprietaire peut anonymiser un compte client."
        raise PermissionDenied(
            msg,
        )

    # 2. Recuperer et verrouiller le client
    client = Client.objects.select_for_update().get(
        pk=client_id,
    )

    # 3. Refuser une anonymisation repetee
    if client.est_anonymise:
        msg = "Ce client est deja anonymise."
        raise ValueError(
            msg,
        )

    # 4. Refuser un compte deja fusionne
    if client.est_fusionne:
        msg = "Impossible d'anonymiser un compte fusionne."
        raise ValueError(
            msg,
        )

    # 5. Effacer les informations personnelles
    client.nom = "Client anonymise"
    client.telephone = None
    client.courriel = ""

    # 6. Marquer le compte comme anonymise
    client.est_anonymise = True
    client.date_anonymisation = timezone.now()

    # 7. Sauvegarder les modifications
    client.save(
        update_fields=[
            "nom",
            "telephone",
            "courriel",
            "est_anonymise",
            "date_anonymisation",
        ],
    )

    JournalAudit.objects.create(
        utilisateur=gerant,
        succursale=None,
        action=JournalAudit.TypeAction.ANONYMISATION,
        objet_id=client.pk,
        description=(f"Anonymisation du client #{client.pk}"),
    )
    return client
