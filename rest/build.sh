#!/usr/bin/env bash
# Script de construction lancé par Render à chaque déploiement
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
