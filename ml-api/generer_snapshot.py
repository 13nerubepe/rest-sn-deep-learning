# ============================================================
# Génère le fichier JSON de la prévision Merck publié avec l'interface Angular.
#
# L'interface affiche ce fichier immédiatement, puis le remplace par le calcul
# de l'API dès qu'il est prêt : plus d'attente pendant que le serveur gratuit
# se réveille et réentraîne NeuralProphet.
#
# Usage (depuis le dossier ml-api/) :
#     python generer_snapshot.py ../web/public/donnees/prevision-merck.json
# puis committez le fichier : Netlify le publie au prochain déploiement.
# ============================================================
import json
import os
import sys

os.environ.setdefault("PREVISION_EPOCHS", "100")           # mêmes réglages que le notebook 2

import main                                                 # noqa: E402  (fonctions de l'API)


def generer(chemin_sortie):
    resultat = main.construire_resultat()
    if not resultat["source"].startswith("Yahoo"):
        # Pas de données fraîches : on garde le fichier précédent plutôt que de publier une prévision périmée.
        raise SystemExit("Yahoo Finance indisponible : fichier non mis à jour.")
    os.makedirs(os.path.dirname(os.path.abspath(chemin_sortie)), exist_ok=True)
    with open(chemin_sortie, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Prévision écrite dans {chemin_sortie} : clôture du {resultat['derniere_date']}, "
          f"J+{resultat['horizon']} = {resultat['previsions'][-1]['prix']} $")


if __name__ == "__main__":
    generer(sys.argv[1] if len(sys.argv) > 1 else "prevision-merck.json")
