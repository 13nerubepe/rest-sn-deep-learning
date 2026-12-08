# ============================================================
# Passerelle Django -> API de Machine Learning (FastAPI, dossier ml-api/)
#
# Chemin d'un appel :  Angular  ->  Django (/api/ml/...)  ->  FastAPI (ml-api)
#
# Le frontend n'appelle plus l'API FastAPI directement : il appelle Django,
# qui transmet la demande à FastAPI et renvoie la réponse telle quelle.
# Avantages : une seule adresse d'API pour Angular, un seul réglage CORS,
# et l'API FastAPI n'a pas besoin d'être exposée au navigateur.
#
# Réglages (config/settings.py, lus depuis l'environnement) :
#   ML_API_URL        adresse de l'API FastAPI (défaut : http://127.0.0.1:8001)
#   ML_API_TIMEOUT    délai d'attente en secondes (défaut : 120 ; la prévision Merck est longue)
#   ML_API_PUBLIQUE   "True" = routes ouvertes sans connexion (défaut), "False" = token JWT exigé
# ============================================================
import requests
from django.conf import settings
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

TAG = ["Machine Learning"]
DOSSIERS_AUTORISES = {"exemples", "graphiques"}            # les deux dossiers servis par ml-api
EXTENSIONS_IMAGES = (".jpg", ".jpeg", ".png", ".webp")


def _permissions():
    """Routes publiques ou réservées aux utilisateurs connectés, selon ML_API_PUBLIQUE."""
    return [AllowAny] if getattr(settings, "ML_API_PUBLIQUE", True) else [IsAuthenticated]


def _url(chemin):
    """Adresse complète d'une route de l'API FastAPI."""
    return settings.ML_API_URL.rstrip("/") + chemin


def _appeler(methode, chemin, **kwargs):
    """Appelle l'API FastAPI. Renvoie (réponse, None) ou (None, réponse d'erreur DRF)."""
    try:
        reponse = requests.request(methode, _url(chemin), timeout=settings.ML_API_TIMEOUT, **kwargs)
        return reponse, None
    except requests.Timeout:
        return None, Response({"detail": "L'API de Machine Learning a mis trop de temps à répondre."}, status=504)
    except requests.RequestException:
        return None, Response({"detail": "L'API de Machine Learning ne répond pas."}, status=503)


def _transmettre(reponse):
    """Renvoie la réponse de FastAPI au frontend : JSON tel quel, sinon le contenu brut."""
    if reponse.headers.get("Content-Type", "").startswith("application/json"):
        return Response(reponse.json(), status=reponse.status_code)
    return HttpResponse(reponse.content, status=reponse.status_code,
                        content_type=reponse.headers.get("Content-Type", "application/octet-stream"))


def _reecrire_urls(liste):
    """Les URL d'images renvoyées par FastAPI (/fichiers/...) pointent désormais vers Django (/api/ml/fichiers/...)."""
    for element in liste:
        if isinstance(element, dict) and str(element.get("url", "")).startswith("/fichiers/"):
            element["url"] = "/api/ml" + element["url"]
    return liste


class _VueML(APIView):
    """Base commune : permissions réglables et documentation Swagger groupée."""

    def get_permissions(self):
        return [p() for p in _permissions()]


@extend_schema(tags=TAG, summary="État de l'API de Machine Learning", responses=OpenApiTypes.OBJECT)
class SanteMLView(_VueML):
    """Vérifie que Django joint bien l'API FastAPI."""

    def get(self, request):
        reponse, erreur = _appeler("GET", "/")
        if erreur:
            return erreur
        return Response({"django": "ok", "ml_api": "ok" if reponse.ok else "erreur",
                         "statut_ml_api": reponse.status_code})


@extend_schema(tags=TAG, summary="Informations sur le modèle de classification", responses=OpenApiTypes.OBJECT)
class ClassificationInfoView(_VueML):
    def get(self, request):
        reponse, erreur = _appeler("GET", "/classification/info")
        return erreur or _transmettre(reponse)


@extend_schema(
    tags=TAG,
    summary="Prédire la maladie de peau sur une image",
    request={"multipart/form-data": inline_serializer(
        name="PredictionImage", fields={"fichier": serializers.ImageField(help_text="Image de la lésion")})},
    parameters=[OpenApiParameter("gradcam", bool, description="Renvoyer la carte Grad-CAM (défaut : true)")],
    responses=OpenApiTypes.OBJECT,
)
class ClassificationPredireView(_VueML):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        fichier = request.FILES.get("fichier")
        if fichier is None:
            return Response({"detail": "Envoyez l'image dans le champ « fichier »."}, status=400)
        gradcam = request.query_params.get("gradcam", "true")
        reponse, erreur = _appeler(
            "POST", "/classification/predire",
            params={"gradcam": gradcam},
            files={"fichier": (fichier.name, fichier.read(), fichier.content_type or "application/octet-stream")},
        )
        return erreur or _transmettre(reponse)


@extend_schema(tags=TAG, summary="Images d'exemple pour tester la classification", responses=OpenApiTypes.OBJECT)
class ClassificationExemplesView(_VueML):
    def get(self, request):
        reponse, erreur = _appeler("GET", "/classification/exemples")
        if erreur:
            return erreur
        if not reponse.ok:
            return _transmettre(reponse)
        return Response(_reecrire_urls(reponse.json()))


@extend_schema(tags=TAG, summary="Graphiques du notebook de classification", responses=OpenApiTypes.OBJECT)
class ClassificationGraphiquesView(_VueML):
    def get(self, request):
        reponse, erreur = _appeler("GET", "/classification/graphiques")
        if erreur:
            return erreur
        if not reponse.ok:
            return _transmettre(reponse)
        return Response(_reecrire_urls(reponse.json()))


@extend_schema(tags=TAG, summary="Prévision du cours de Merck sur 20 jours", responses=OpenApiTypes.OBJECT)
class PrevisionMerckView(_VueML):
    def get(self, request):
        reponse, erreur = _appeler("GET", "/prevision/merck")
        return erreur or _transmettre(reponse)


@extend_schema(tags=TAG, summary="Image d'exemple ou graphique (fichier PNG/JPG)", responses={(200, "image/*"): OpenApiTypes.BINARY})
class FichierMLView(APIView):
    """Toujours public : une balise <img> du navigateur n'envoie pas de token."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, dossier, nom):
        # Garde-fous : seulement les deux dossiers prévus et des noms d'images simples.
        if dossier not in DOSSIERS_AUTORISES or not nom.lower().endswith(EXTENSIONS_IMAGES) or ".." in nom:
            return Response({"detail": "Fichier introuvable."}, status=404)
        reponse, erreur = _appeler("GET", f"/fichiers/{dossier}/{nom}")
        if erreur:
            return erreur
        resultat = HttpResponse(reponse.content, status=reponse.status_code,
                                content_type=reponse.headers.get("Content-Type", "application/octet-stream"))
        if reponse.ok:
            resultat["Cache-Control"] = "public, max-age=3600"     # le navigateur garde l'image une heure
        return resultat
