from functools import wraps
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone

from cafe_fidelite.loyalty.forms import AnonymisationClientForm
from cafe_fidelite.loyalty.forms import FusionClientForm
from cafe_fidelite.loyalty.services import anonymiser_client
from cafe_fidelite.loyalty.services import fusionner_clients
from cafe_fidelite.loyalty.services_promotions import creer_promotion
from cafe_fidelite.loyalty.services_promotions import modifier_promotion
from cafe_fidelite.loyalty.services_promotions import terminer_promotion

from .forms import AnnulationTransactionForm
from .forms import ClientForm
from .forms import PromotionForm
from .forms import RapportStatistiquesForm
from .models import Achat
from .models import CartePrepayee
from .models import Client
from .models import EmissionCarte
from .models import Fidelite
from .models import JournalAudit
from .models import Promotion
from .models import Succursale
from .rapports import generer_rapport
from .rapports import generer_rapport_promotions
from .services import annuler_achat_payant
from .services import annuler_utilisation_carte
from .services import annuler_utilisation_recompense
from .services import annuler_vente_carte
from .services import emettre_carte_prepayee
from .services import enregistrer_achat_payant
from .services import utiliser_carte_prepayee
from .services import utiliser_recompense
from .services_succursales import est_employe
from .services_succursales import est_gerant
from .services_succursales import est_proprietaire
from .services_succursales import obtenir_succursale_active
from .services_succursales import obtenir_succursale_session
from .services_succursales import obtenir_succursales_autorisees


def employe_required(view_func):
    """
    Autorise les baristas, les gerants
    et les proprietaires.
    """

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not est_employe(request.user):
            msg = "Vous ne possedez pas les droits requis."
            raise PermissionDenied(
                msg,
            )

        if not obtenir_succursales_autorisees(
            request.user,
        ).exists():
            msg = "Aucune succursale autorisee."
            raise PermissionDenied(
                msg,
            )

        return view_func(
            request,
            *args,
            **kwargs,
        )

    return wrapper


def gerant_required(view_func):
    """
    Autorise les gerants et les proprietaires.
    """

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not (est_gerant(request.user) or est_proprietaire(request.user)):
            msg = "Acces reserve aux gerants et aux proprietaires."
            raise PermissionDenied(
                msg,
            )

        if not est_proprietaire(request.user):
            if not obtenir_succursales_autorisees(
                request.user,
            ).exists():
                msg = "Aucune succursale autorisee."
                raise PermissionDenied(
                    msg,
                )

        return view_func(
            request,
            *args,
            **kwargs,
        )

    return wrapper


def succursale_required(view_func):
    """
    Exige une succursale active et autorisee.
    """

    @employe_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        try:
            request.succursale = obtenir_succursale_session(request)

        except PermissionDenied:
            if request.method != "GET":
                raise

            return redirect(
                "loyalty:choisir_succursale",
            )

        return view_func(
            request,
            *args,
            **kwargs,
        )

    return wrapper


@employe_required
def choisir_succursale(request):
    """
    Permet a un employe de selectionner
    sa succursale active.
    """

    succursales = obtenir_succursales_autorisees(
        request.user,
    )

    if request.method == "POST":
        try:
            succursale_id = int(
                request.POST.get("succursale_id", ""),
            )

        except (TypeError, ValueError):
            msg = "Identifiant de succursale invalide."
            raise PermissionDenied(
                msg,
            ) from None

        succursale = obtenir_succursale_active(
            request.user,
            succursale_id,
        )

        request.session["succursale_active_id"] = succursale.pk

        return redirect(
            "loyalty:client_recherche_creation",
        )

    # Selection automatique si un seul cafe

    if succursales.count() == 1:
        succursale = succursales.first()

        request.session["succursale_active_id"] = succursale.pk

        return redirect(
            "loyalty:client_recherche_creation",
        )

    return render(
        request,
        "loyalty/choisir_succursale.html",
        {
            "succursales": succursales,
            "succursale_active_id": request.session.get(
                "succursale_active_id",
            ),
        },
    )


@succursale_required
def client_recherche_creation(request):
    telephone = request.GET.get("telephone", "")
    client = None

    # Création d'un nouveau client
    if request.method == "POST":
        formulaire = ClientForm(request.POST)

        if formulaire.is_valid():
            client_cree = formulaire.save()

            messages.success(
                request,
                f"Le client {client_cree.nom} a été créé avec succès.",
            )

            return redirect("loyalty:client_recherche_creation")
    else:
        formulaire = ClientForm()

    # Recherche d'un client existant
    if telephone:
        client = Client.objects.filter(telephone=telephone).first()

    contexte = {
        "telephone": telephone,
        "client": client,
        "formulaire": formulaire,
    }

    return render(
        request,
        "loyalty/client_recherche_creation.html",
        contexte,
    )


def proprietaire_required(view_func):
    """
    Autorise uniquement les proprietaires.
    """

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not est_proprietaire(request.user):
            msg = "Acces reserve aux proprietaires."
            raise PermissionDenied(
                msg,
            )

        return view_func(
            request,
            *args,
            **kwargs,
        )

    return wrapper


@succursale_required
def enregistrer_achat(request, client_id):

    client = get_object_or_404(
        Client,
        id=client_id,
    )

    fidelite, _ = Fidelite.objects.get_or_create(
        client=client,
    )

    succursale = request.succursale

    if request.method == "POST":
        action = request.POST.get("action")

        try:
            # 1. Achat payant

            if action == "achat_payant":
                achat = enregistrer_achat_payant(
                    client,
                    employe=request.user,
                    succursale=succursale,
                )

                fidelite.refresh_from_db()

                messages.success(
                    request,
                    (
                        f"Achat enregistré dans "
                        f"{succursale.nom}. "
                        f"Étampes : {fidelite.progression}. "
                        f"Récompenses : {fidelite.recompenses}. "
                        f"Étampes normales : {achat.etampes_ajoutees}. "
                        f"Étampes bonus : {achat.etampes_bonus}. "
                        f"Dette remboursée : "
                        f"{achat.dette_remboursee}. "
                        f"Récompenses générées : "
                        f"{achat.recompenses_generees}. "
                        f"Promotion : "
                        f"{achat.promotion.nom if achat.promotion else 'aucune'}."
                    ),
                )

            # 2. Utilisation d'une recompense

            elif action == "utiliser_recompense":
                achat = utiliser_recompense(
                    client,
                    employe=request.user,
                    succursale=succursale,
                )

                if achat is not None:
                    messages.success(
                        request,
                        (f"Récompense utilisée dans {succursale.nom}."),
                    )

                else:
                    messages.error(
                        request,
                        "Aucune récompense disponible.",
                    )

            # 3. Vente d'une carte prepayee

            elif action == "emettre_carte":
                carte = emettre_carte_prepayee(
                    client,
                    employe=request.user,
                    succursale=succursale,
                )

                messages.success(
                    request,
                    (
                        f"Carte prépayée #{carte.pk} "
                        f"émise dans {succursale.nom}. "
                        f"Solde : {carte.cafes_restants} cafés."
                    ),
                )

            # 4. Consommation prepayee

            elif action == "utiliser_carte":
                carte_id = request.POST.get("carte_id")

                carte = get_object_or_404(
                    CartePrepayee,
                    id=carte_id,
                    client=client,
                )

                achat = utiliser_carte_prepayee(
                    carte,
                    employe=request.user,
                    succursale=succursale,
                )

                if achat is not None:
                    carte.refresh_from_db()

                    messages.success(
                        request,
                        (
                            f"Café consommé dans "
                            f"{succursale.nom}. "
                            f"Solde restant : "
                            f"{carte.cafes_restants} cafés."
                        ),
                    )

                else:
                    messages.error(
                        request,
                        "Cette carte ne peut plus être utilisée.",
                    )

            else:
                messages.error(
                    request,
                    "Action inconnue.",
                )

        except ValueError as erreur:
            messages.error(
                request,
                str(erreur),
            )

        return redirect(
            "loyalty:enregistrer_achat",
            client_id=client.id,
        )

    cartes_prepayees = CartePrepayee.objects.filter(client=client).order_by(
        "-date_emission",
    )

    dernier_achat = (
        Achat.objects.filter(client=client)
        .select_related("promotion")
        .order_by("-pk")
        .first()
    )

    contexte = {
        "client": client,
        "fidelite": fidelite,
        "cartes_prepayees": cartes_prepayees,
        "succursale": succursale,
        "dernier_achat": dernier_achat,
    }

    return render(
        request,
        "loyalty/enregistrer_achat.html",
        contexte,
    )


@gerant_required
def rapport_statistiques(request):
    """
    Le gerant consulte uniquement sa succursale.

    Le proprietaire peut consulter une succursale
    ou l'ensemble du reseau.
    """

    proprietaire = est_proprietaire(request.user)

    # 1. Determiner les succursales accessibles

    if proprietaire:
        succursales = Succursale.objects.all()

        succursale_gerant = None

    else:
        succursales = obtenir_succursales_autorisees(
            request.user,
        )

        succursale_gerant = succursales.first()

        if succursale_gerant is None:
            msg = "Aucune succursale autorisee."
            raise PermissionDenied(
                msg,
            )

    # 2. Construire le formulaire

    formulaire = RapportStatistiquesForm(
        request.GET or None,
        succursales=succursales,
        est_proprietaire=proprietaire,
    )

    rapport = None

    # 3. Generer le rapport

    if formulaire.is_valid():
        date_debut = formulaire.cleaned_data["date_debut"]

        date_fin = formulaire.cleaned_data["date_fin"]

        if proprietaire:
            succursale = formulaire.cleaned_data["succursale"]

        else:
            succursale = succursale_gerant

        rapport = generer_rapport(
            date_debut,
            date_fin,
            succursale=succursale,
        )

    # 4. Afficher le resultat

    return render(
        request,
        "loyalty/rapport_statistiques.html",
        {
            "formulaire": formulaire,
            "rapport": rapport,
            "est_proprietaire": proprietaire,
            "succursale_gerant": succursale_gerant,
        },
    )


@gerant_required
def rapport_promotions(request):
    """
    Rapport promotionnel local ou global.

    Le gerant est limite a sa succursale. Le proprietaire peut
    selectionner une succursale ou tout le reseau.
    """

    proprietaire = est_proprietaire(request.user)

    if proprietaire:
        succursales = Succursale.objects.filter(active=True)
        succursale_gerant = None
    else:
        succursales = obtenir_succursales_autorisees(request.user)
        succursale_gerant = succursales.first()
        if succursale_gerant is None:
            msg = "Aucune succursale autorisee."
            raise PermissionDenied(
                msg,
            )

    formulaire = RapportStatistiquesForm(
        request.GET or None,
        succursales=succursales,
        est_proprietaire=proprietaire,
    )

    rapport = None
    if formulaire.is_valid():
        date_debut = formulaire.cleaned_data["date_debut"]
        date_fin = formulaire.cleaned_data["date_fin"]

        if proprietaire:
            succursale = formulaire.cleaned_data["succursale"]
        else:
            succursale_param = request.GET.get("succursale")
            if succursale_param:
                try:
                    succursale_param_id = int(succursale_param)
                except (TypeError, ValueError) as erreur:
                    msg = "Succursale invalide."
                    raise PermissionDenied(
                        msg,
                    ) from erreur
                if succursale_param_id not in set(
                    succursales.values_list("pk", flat=True),
                ):
                    msg = "Vous ne pouvez pas consulter cette succursale."
                    raise PermissionDenied(
                        msg,
                    )
            succursale = succursale_gerant

        rapport = generer_rapport_promotions(
            date_debut,
            date_fin,
            succursale=succursale,
        )

    return render(
        request,
        "loyalty/rapport_promotions.html",
        {
            "formulaire": formulaire,
            "rapport": rapport,
            "est_proprietaire": proprietaire,
            "succursale_gerant": succursale_gerant,
        },
    )


@proprietaire_required
def fusion_clients(request):
    """
    Interface de fusion reservee au proprietaire.
    """

    if request.method == "POST":
        form = FusionClientForm(request.POST)

        if form.is_valid():
            principal = form.cleaned_data["client_principal"]

            secondaire = form.cleaned_data["client_secondaire"]

            try:
                fusion = fusionner_clients(
                    client_principal_id=principal.pk,
                    client_secondaire_id=secondaire.pk,
                    gerant=request.user,
                )

            except (ValueError, PermissionError) as erreur:
                form.add_error(None, str(erreur))

            else:
                messages.success(
                    request,
                    (f"Fusion effectuee avec succes. Reference : #{fusion.pk}."),
                )

                return redirect(
                    "loyalty:fusion_clients",
                )

    else:
        form = FusionClientForm()

    return render(
        request,
        "loyalty/fusion_clients.html",
        {
            "form": form,
        },
    )


@proprietaire_required
def anonymisation_client(request):
    """
    Interface d'anonymisation reservee au proprietaire.
    """

    if request.method == "POST":
        form = AnonymisationClientForm(request.POST)

        if form.is_valid():
            client = form.cleaned_data["client"]

            try:
                anonymiser_client(
                    client_id=client.pk,
                    gerant=request.user,
                )

            except (ValueError, PermissionError) as erreur:
                form.add_error(None, str(erreur))

            else:
                messages.success(
                    request,
                    "Le client a ete anonymise avec succes.",
                )

                return redirect(
                    "loyalty:anonymisation_client",
                )

    else:
        form = AnonymisationClientForm()

    return render(
        request,
        "loyalty/anonymisation_client.html",
        {
            "form": form,
        },
    )


@gerant_required
def journal_audit(request):
    """
    Affiche le journal des operations sensibles.

    Le gerant consulte uniquement les operations
    de sa succursale.

    Le proprietaire consulte toutes les operations
    du reseau.
    """

    # 1. Recuperer les journaux

    journaux = JournalAudit.objects.select_related(
        "utilisateur",
        "succursale",
    )

    # 2. Filtrer selon les permissions

    if not est_proprietaire(request.user):
        succursales = obtenir_succursales_autorisees(
            request.user,
        )

        journaux = journaux.filter(
            succursale__in=succursales,
        ).exclude(
            action__in=[
                JournalAudit.TypeAction.FUSION,
                JournalAudit.TypeAction.ANONYMISATION,
                JournalAudit.TypeAction.REGLE_FIDELITE,
            ],
        )

    # 3. Recuperer les 100 dernieres operations

    journaux = journaux.order_by(
        "-date_action",
        "-pk",
    )[:100]

    # 4. Afficher le journal

    return render(
        request,
        "loyalty/journal_audit.html",
        {
            "journaux": journaux,
        },
    )


def _verifier_transaction_annulable(
    type_transaction,
    transaction_id,
    achats,
    emissions,
):
    transactions = emissions if type_transaction == "vente_carte" else achats
    if not transactions.filter(pk=transaction_id).exists():
        msg = "Transaction inexistante ou non autorisee."
        raise PermissionDenied(msg)


def _executer_annulation_transaction(
    type_transaction,
    transaction_id,
    utilisateur,
    motif,
):
    match type_transaction:
        case "payant":
            annuler_achat_payant(
                achat_id=transaction_id,
                gerant=utilisateur,
                motif=motif,
            )
        case "gratuit":
            annuler_utilisation_recompense(
                achat_id=transaction_id,
                gerant=utilisateur,
                motif=motif,
            )
        case "prepaye":
            annuler_utilisation_carte(
                achat_id=transaction_id,
                gerant=utilisateur,
                motif=motif,
            )
        case "vente_carte":
            annuler_vente_carte(
                emission_id=transaction_id,
                gerant=utilisateur,
                motif=motif,
            )
        case _:
            msg = "Type de transaction invalide."
            raise ValueError(msg)


@gerant_required
def annuler_transaction(request):
    """
    Permet au gerant d'annuler une transaction
    de sa succursale.

    Le proprietaire peut acceder aux transactions
    de toutes les succursales.
    """

    # 1. Recuperer les transactions

    achats = Achat.objects.select_related(
        "client",
        "employe",
        "succursale",
    )

    emissions = EmissionCarte.objects.select_related(
        "carte__client",
        "succursale",
    )

    # 2. Filtrer selon les permissions

    if not est_proprietaire(request.user):
        succursales = obtenir_succursales_autorisees(
            request.user,
        )

        achats = achats.filter(
            succursale__in=succursales,
        )

        emissions = emissions.filter(
            succursale__in=succursales,
        )

    # 3. Traiter le formulaire

    if request.method == "POST":
        form = AnnulationTransactionForm(request.POST)

        if form.is_valid():
            type_transaction = form.cleaned_data["type_transaction"]

            transaction_id = form.cleaned_data["transaction_id"]

            motif = form.cleaned_data["motif"]

            try:
                _verifier_transaction_annulable(
                    type_transaction,
                    transaction_id,
                    achats,
                    emissions,
                )
                _executer_annulation_transaction(
                    type_transaction,
                    transaction_id,
                    request.user,
                    motif,
                )

            except (
                Achat.DoesNotExist,
                EmissionCarte.DoesNotExist,
            ):
                form.add_error(
                    "transaction_id",
                    "Transaction introuvable.",
                )

            except (ValueError, PermissionError) as erreur:
                form.add_error(None, str(erreur))

            else:
                messages.success(
                    request,
                    "Transaction annulee avec succes.",
                )

                return redirect(
                    "loyalty:annuler_transaction",
                )

    else:
        form = AnnulationTransactionForm()

    # 4. Recuperer les 20 derniers achats autorises

    achats_recents = achats.order_by("-pk")[:20]

    # 5. Recuperer les 20 dernieres ventes autorisees

    ventes_cartes = emissions.order_by("-pk")[:20]

    # 6. Afficher la page

    return render(
        request,
        "loyalty/annuler_transaction.html",
        {
            "form": form,
            "achats_recents": achats_recents,
            "ventes_cartes": ventes_cartes,
        },
    )


def _promotions_accessibles(utilisateur):
    if est_proprietaire(utilisateur):
        return Promotion.objects.all()

    succursales = obtenir_succursales_autorisees(utilisateur)
    return Promotion.objects.filter(
        Q(succursale__isnull=True) | Q(succursale__in=succursales),
    ).distinct()


def _etat_promotion(promotion):
    if promotion.est_terminee:
        return "terminée"

    maintenant = timezone.now()
    if promotion.date_debut > maintenant:
        return "planifiée"

    if promotion.date_fin is not None and promotion.date_fin < maintenant:
        return "expirée"

    return "active"


@employe_required
def liste_promotions(request):
    promotions = _promotions_accessibles(request.user)

    etat = request.GET.get("etat", "")
    succursale_id = request.GET.get("succursale", "")

    if succursale_id:
        promotions = promotions.filter(
            succursale_id=succursale_id,
        )

    items = []
    maintenant = timezone.now()
    for promotion in promotions.order_by(
        "-date_debut",
        "-pk",
    ):
        item_etat = _etat_promotion(promotion)
        applicable_aujourd_hui = False
        if item_etat == "active":
            if promotion.type_promotion == Promotion.TypePromotion.TEMPORAIRE:
                applicable_aujourd_hui = True
            else:
                aujourd_hui = timezone.localtime(
                    maintenant,
                    ZoneInfo("America/Toronto"),
                ).weekday()
                applicable_aujourd_hui = promotion.jour_semaine == aujourd_hui

        if etat and item_etat != etat:
            continue

        items.append(
            {
                "promotion": promotion,
                "etat": item_etat,
                "applicable_aujourd_hui": applicable_aujourd_hui,
            },
        )

    return render(
        request,
        "loyalty/liste_promotions.html",
        {
            "items": items,
            "etat": etat,
            "succursale_id": succursale_id,
            "succursales": obtenir_succursales_autorisees(
                request.user,
            ),
            "peut_gerer": (est_gerant(request.user) or est_proprietaire(request.user)),
            "est_proprietaire": est_proprietaire(request.user),
        },
    )


@gerant_required
def creer_promotion_view(request):
    form = PromotionForm(
        request.POST or None,
        utilisateur=request.user,
    )

    if request.method == "POST" and form.is_valid():
        try:
            creer_promotion(
                utilisateur=request.user,
                promotion=form.save(commit=False),
            )
        except (ValidationError, PermissionDenied) as erreur:
            if hasattr(erreur, "message_dict"):
                for champ, messages_erreur in erreur.message_dict.items():
                    for message_erreur in messages_erreur:
                        form.add_error(champ, message_erreur)
            else:
                form.add_error(
                    None,
                    str(erreur),
                )
        else:
            messages.success(
                request,
                "Promotion créée avec succès.",
            )
            return redirect("loyalty:liste_promotions")

    return render(
        request,
        "loyalty/formulaire_promotion.html",
        {
            "form": form,
            "titre": "Créer une promotion",
        },
    )


@gerant_required
def modifier_promotion_view(request, promotion_id):
    promotion = get_object_or_404(
        _promotions_accessibles(request.user),
        pk=promotion_id,
    )

    if promotion.est_terminee:
        messages.error(
            request,
            "Une promotion terminée ne peut pas être modifiée.",
        )
        return redirect("loyalty:liste_promotions")

    if (
        est_gerant(request.user)
        and not est_proprietaire(request.user)
        and promotion.succursale_id is None
    ):
        msg = "Un gérant ne peut pas modifier une promotion globale."
        raise PermissionDenied(
            msg,
        )

    form = PromotionForm(
        request.POST or None,
        instance=promotion,
        utilisateur=request.user,
    )

    if request.method == "POST" and form.is_valid():
        donnees = form.cleaned_data
        try:
            modifier_promotion(
                promotion.pk,
                request.user,
                nom=donnees["nom"],
                type_promotion=donnees["type_promotion"],
                nombre_etampes=donnees["nombre_etampes"],
                date_fin=donnees["date_fin"],
                jour_semaine=donnees["jour_semaine"],
                succursale=donnees["succursale"],
            )
        except (ValidationError, PermissionDenied) as erreur:
            if hasattr(erreur, "message_dict"):
                for champ, messages_erreur in erreur.message_dict.items():
                    for message_erreur in messages_erreur:
                        form.add_error(champ, message_erreur)
            else:
                form.add_error(None, str(erreur))
        else:
            messages.success(
                request,
                "Promotion modifiée avec succès.",
            )
            return redirect("loyalty:liste_promotions")

    return render(
        request,
        "loyalty/formulaire_promotion.html",
        {
            "form": form,
            "titre": "Modifier une promotion",
            "promotion": promotion,
        },
    )


@gerant_required
def terminer_promotion_view(request, promotion_id):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    promotion = get_object_or_404(
        _promotions_accessibles(request.user),
        pk=promotion_id,
    )

    if (
        est_gerant(request.user)
        and not est_proprietaire(request.user)
        and promotion.succursale_id is None
    ):
        msg = "Un gérant ne peut pas terminer une promotion globale."
        raise PermissionDenied(
            msg,
        )

    try:
        terminer_promotion(
            promotion.pk,
            request.user,
            timezone.now(),
        )
    except (ValidationError, PermissionDenied) as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(
            request,
            "Promotion terminée avec succès.",
        )

    return redirect("loyalty:liste_promotions")
