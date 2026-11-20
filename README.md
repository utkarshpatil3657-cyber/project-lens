# NutriLife

NutriLife is a Django nutrition and food diary application for tracking meals, water, daily targets, analytics, foods, and Indian recipes.

## Requirements

- Windows, macOS, or Linux
- Python 3.10 or newer
- MySQL 8.0, if using MySQL (optional)

## Quick Start with SQLite

SQLite needs no separate database server and is the easiest setup for local development.

```powershell
cd "d:\Claude\project lens"

py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

Copy-Item .env.example .env
```

Open `.env` and set:

```env
SECRET_KEY=replace-with-a-long-random-string
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
DB_ENGINE=sqlite
```

Then run migrations, load sample data, and start the server:

```powershell
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

Open http://127.0.0.1:8000/

Demo login:

- Username: `demo`
- Password: `nutrilife123`

## MySQL Setup

If you want to use MySQL instead of SQLite:

1. Create a database and user in MySQL.

```sql
CREATE DATABASE nutrilife_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'nutrilife'@'localhost' IDENTIFIED BY 'change-me';
GRANT ALL PRIVILEGES ON nutrilife_db.* TO 'nutrilife'@'localhost';
FLUSH PRIVILEGES;
```

2. Configure `.env`:

```env
SECRET_KEY=replace-with-a-long-random-string
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DB_ENGINE=mysql
DB_NAME=nutrilife_db
DB_USER=nutrilife
DB_PASSWORD=change-me
DB_HOST=127.0.0.1
DB_PORT=3306
```

On Windows, `mysqlclient` may require Microsoft C++ Build Tools. If SQLite is sufficient for development, use the SQLite setup above.

## macOS or Linux

```bash
cd "project lens"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Set `DB_ENGINE=sqlite` in `.env`, then run:

```bash
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

## Useful Commands

```powershell
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py seed_data
python manage.py seed_data --skip-demo
python manage.py createsuperuser
python manage.py runserver
```

The Django admin is available at http://127.0.0.1:8000/admin/ after creating a superuser.

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | Development fallback |
| `DEBUG` | Enables development behaviour | `True` |
| `ALLOWED_HOSTS` | Comma-separated allowed hosts | `127.0.0.1,localhost` |
| `DB_ENGINE` | `sqlite` or `mysql` | `mysql` |
| `DB_NAME` | Database name | `nutrilife_db` |
| `DB_USER` | Database username | `root` |
| `DB_PASSWORD` | Database password | Empty |
| `DB_HOST` | Database host | `127.0.0.1` |
| `DB_PORT` | Database port | `3306` |

Never commit `.env`. It is excluded by `.gitignore`.

## Project Structure

- `accounts/` - Registration, login, profiles, onboarding, and settings
- `core/` - Shared views, context, utilities, and seed command
- `diary/` - Meal diary, water tracking, dashboard, and analytics
- `foods/` - Food list and details
- `recipes/` - Recipe list and details
- `templates/` - Django templates
- `static/` - CSS, JavaScript, and images
