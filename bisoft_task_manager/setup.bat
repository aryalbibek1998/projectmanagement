@echo off
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
echo Setup complete. Run: python manage.py createsuperuser
echo Then run: python manage.py runserver
