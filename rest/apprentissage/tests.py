"""Tests de la passerelle Django -> API de Machine Learning.
L'API FastAPI est simulée (requests.request est remplacé) : aucun modèle ni serveur n'est nécessaire."""
from unittest.mock import MagicMock, patch

import requests
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

CIBLE = "apprentissage.views.requests.request"


def fausse_reponse(status=200, json_data=None, content=b"", content_type="application/json"):
    r = MagicMock()
    r.status_code = status
    r.ok = 200 <= status < 400
    r.headers = {"Content-Type": content_type}
    r.json.return_value = json_data
    r.content = content
    return r


@override_settings(ML_API_URL="http://ml.test", ML_API_TIMEOUT=5, ML_API_PUBLIQUE=True)
class PasserelleMLTests(APITestCase):

    @patch(CIBLE)
    def test_info_transmet_le_json_et_appelle_la_bonne_adresse(self, appel):
        appel.return_value = fausse_reponse(json_data={"architecture": "resnet18"})
        r = self.client.get("/api/ml/classification/info/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"architecture": "resnet18"})
        methode, url = appel.call_args.args
        self.assertEqual((methode, url), ("GET", "http://ml.test/classification/info"))
        self.assertEqual(appel.call_args.kwargs["timeout"], 5)

    @patch(CIBLE)
    def test_api_ml_eteinte_renvoie_503(self, appel):
        appel.side_effect = requests.ConnectionError()
        r = self.client.get("/api/ml/prevision/merck/")
        self.assertEqual(r.status_code, 503)
        self.assertIn("ne répond pas", r.json()["detail"])

    @patch(CIBLE)
    def test_api_ml_trop_lente_renvoie_504(self, appel):
        appel.side_effect = requests.Timeout()
        self.assertEqual(self.client.get("/api/ml/prevision/merck/").status_code, 504)

    @patch(CIBLE)
    def test_erreur_de_fastapi_transmise_telle_quelle(self, appel):
        appel.return_value = fausse_reponse(status=503, json_data={"detail": "Modèle absent"})
        r = self.client.get("/api/ml/classification/info/")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["detail"], "Modèle absent")

    @patch(CIBLE)
    def test_predire_transmet_l_image_et_gradcam(self, appel):
        appel.return_value = fausse_reponse(json_data={"prediction": {"classe": "Eczema"}})
        image = SimpleUploadedFile("peau.jpg", b"\xff\xd8\xff fausse image", content_type="image/jpeg")
        r = self.client.post("/api/ml/classification/predire/?gradcam=false", {"fichier": image}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["prediction"]["classe"], "Eczema")
        kwargs = appel.call_args.kwargs
        self.assertEqual(appel.call_args.args, ("POST", "http://ml.test/classification/predire"))
        self.assertEqual(kwargs["params"], {"gradcam": "false"})
        nom, contenu, type_mime = kwargs["files"]["fichier"]
        self.assertEqual((nom, contenu, type_mime), ("peau.jpg", b"\xff\xd8\xff fausse image", "image/jpeg"))

    def test_predire_sans_fichier_renvoie_400(self):
        self.assertEqual(self.client.post("/api/ml/classification/predire/", {}, format="multipart").status_code, 400)

    @patch(CIBLE)
    def test_exemples_urls_reecrites_vers_django(self, appel):
        appel.return_value = fausse_reponse(json_data=[{"classe": "Eczema", "fichier": "Eczema__1.jpg",
                                                         "url": "/fichiers/exemples/Eczema__1.jpg"}])
        r = self.client.get("/api/ml/classification/exemples/")
        self.assertEqual(r.json()[0]["url"], "/api/ml/fichiers/exemples/Eczema__1.jpg")

    @patch(CIBLE)
    def test_graphiques_urls_reecrites_vers_django(self, appel):
        appel.return_value = fausse_reponse(json_data=[{"fichier": "matrice.png", "url": "/fichiers/graphiques/matrice.png"}])
        r = self.client.get("/api/ml/classification/graphiques/")
        self.assertEqual(r.json()[0]["url"], "/api/ml/fichiers/graphiques/matrice.png")

    @patch(CIBLE)
    def test_fichier_image_relaye(self, appel):
        appel.return_value = fausse_reponse(content=b"PNGDATA", content_type="image/png")
        r = self.client.get("/api/ml/fichiers/graphiques/matrice.png")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, b"PNGDATA")
        self.assertEqual(r["Content-Type"], "image/png")
        self.assertEqual(appel.call_args.args, ("GET", "http://ml.test/fichiers/graphiques/matrice.png"))

    def test_fichier_dossier_ou_extension_interdits(self):
        self.assertEqual(self.client.get("/api/ml/fichiers/secret/a.png").status_code, 404)
        self.assertEqual(self.client.get("/api/ml/fichiers/exemples/main.py").status_code, 404)

    @patch(CIBLE)
    def test_sante(self, appel):
        appel.return_value = fausse_reponse(json_data={"message": "API Deep Learning en ligne"})
        self.assertEqual(self.client.get("/api/ml/sante/").json()["ml_api"], "ok")

    @override_settings(ML_API_PUBLIQUE=False)
    @patch(CIBLE)
    def test_token_exige_si_api_non_publique(self, appel):
        appel.return_value = fausse_reponse(json_data={})
        self.assertEqual(self.client.get("/api/ml/classification/info/").status_code, 401)
        # Les images restent publiques (balise <img> sans token)
        appel.return_value = fausse_reponse(content=b"x", content_type="image/png")
        self.assertEqual(self.client.get("/api/ml/fichiers/exemples/a.png").status_code, 200)
