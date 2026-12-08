# Routes de la passerelle Machine Learning, montées sous /api/ml/ (voir config/urls.py).
# Chaque route Django correspond à une route de l'API FastAPI (ml-api/main.py).
from django.urls import path

from .views import (
    ClassificationExemplesView,
    ClassificationGraphiquesView,
    ClassificationInfoView,
    ClassificationPredireView,
    FichierMLView,
    PrevisionMerckView,
    SanteMLView,
)

urlpatterns = [
    path("ml/sante/", SanteMLView.as_view(), name="ml-sante"),
    path("ml/classification/info/", ClassificationInfoView.as_view(), name="ml-classification-info"),
    path("ml/classification/predire/", ClassificationPredireView.as_view(), name="ml-classification-predire"),
    path("ml/classification/exemples/", ClassificationExemplesView.as_view(), name="ml-classification-exemples"),
    path("ml/classification/graphiques/", ClassificationGraphiquesView.as_view(), name="ml-classification-graphiques"),
    path("ml/prevision/merck/", PrevisionMerckView.as_view(), name="ml-prevision-merck"),
    # Images d'exemple et graphiques : <dossier> = exemples ou graphiques
    path("ml/fichiers/<str:dossier>/<str:nom>", FichierMLView.as_view(), name="ml-fichier"),
]
