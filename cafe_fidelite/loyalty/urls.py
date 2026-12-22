from django.urls import path

from . import views

app_name = "loyalty"

urlpatterns = [
    path("", views.client_recherche_creation, name="client_recherche_creation"),
    path(
        "<int:client_id>/achat/",
        views.enregistrer_achat,
        name="enregistrer_achat",
    ),
    path(
        "rapports/",
        views.rapport_statistiques,
        name="rapport_statistiques",
    ),
    path(
        "rapports/promotions/",
        views.rapport_promotions,
        name="rapport_promotions",
    ),
    path(
        "fusion/",
        views.fusion_clients,
        name="fusion_clients",
    ),
    path(
        "anonymisation/",
        views.anonymisation_client,
        name="anonymisation_client",
    ),
    path(
        "audit/",
        views.journal_audit,
        name="journal_audit",
    ),
    path(
        "annulations/",
        views.annuler_transaction,
        name="annuler_transaction",
    ),
    path(
        "succursales/choisir/",
        views.choisir_succursale,
        name="choisir_succursale",
    ),
    path(
        "promotions/",
        views.liste_promotions,
        name="liste_promotions",
    ),
    path(
        "promotions/creer/",
        views.creer_promotion_view,
        name="creer_promotion",
    ),
    path(
        "promotions/<int:promotion_id>/modifier/",
        views.modifier_promotion_view,
        name="modifier_promotion",
    ),
    path(
        "promotions/<int:promotion_id>/terminer/",
        views.terminer_promotion_view,
        name="terminer_promotion",
    ),
]
