#!/usr/bin/env bash
# Render build script. Set this as the Build Command in the Render dashboard:
#   bash build.sh
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py seed_data
