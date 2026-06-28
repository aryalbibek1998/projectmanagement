#!/usr/bin/env bash
set -e
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
printf '\nSetup complete. Create the first Main Admin with:\n  source .venv/bin/activate\n  python manage.py createsuperuser\n  python manage.py runserver\n'
