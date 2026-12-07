from django.apps import AppConfig


class ApprentissageConfig(AppConfig):
    """Passerelle Django vers l'API de Machine Learning (FastAPI, dossier ml-api/)."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apprentissage'
    verbose_name = "Machine Learning (passerelle vers ml-api)"
