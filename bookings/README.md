# CineSpot

CineSpot is a Django movie-ticket booking application.

## Local development

Requires Python 3.12 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

The example environment file enables Django's development mode and uses the
local SQLite database. Do not use its development secret in a deployed
environment.

## Production deployment

Deploy on a Linux Python host with PostgreSQL and HTTPS enabled. Set these
environment variables in the hosting provider's secret/configuration settings:

| Variable | Required value |
| --- | --- |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | A newly generated, private Django secret |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames, without schemes |
| `DATABASE_URL` | Persistent PostgreSQL connection URL |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated origins, including `https://` |

Generate a secret key with:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

For HTTPS deployments, keep `DJANGO_SECURE_SSL_REDIRECT=True` and
`DJANGO_HSTS_SECONDS=31536000`. The host's trusted reverse proxy must set
`X-Forwarded-Proto: https`; Django uses that header to recognize secure
requests. Do not enable HSTS until HTTPS is working for the domain. HSTS
subdomain protection and browser preload remain disabled by default; only
enable them if every affected subdomain supports HTTPS and you intend to
preload the domain.

Install dependencies during the build, then run these commands as a release
step before serving traffic:

```text
python manage.py migrate --noinput
python manage.py collectstatic --noinput
```

The included `Procfile` starts the application with Gunicorn. Create the first
administrator after the database is migrated:

```text
python manage.py createsuperuser
```

Before release, verify the production settings with:

```text
python manage.py check --deploy
```

The SQLite database and collected static files are intentionally ignored by
Git; production data must live in the configured persistent database. A fresh
production database is populated by migrations, but the local SQLite database
is not copied automatically. Plan a secure data import if you need to retain
local users, additional movies, bookings, or demo transaction records.

## Payment status

Checkout currently displays a demo confirmation and does not contact or verify
payments with a provider. The admin transaction history records that demo
confirmation; it is not proof that money was collected. Integrate a payment
provider and verify its server-side payment result before accepting real
payments.
