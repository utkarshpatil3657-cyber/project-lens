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
python manage.py test
python manage.py seed_data
python manage.py seed_data --skip-demo
python manage.py createsuperuser
python manage.py runserver
```

The Django admin is available at http://127.0.0.1:8000/admin/ after creating a superuser.

## Account and data tools

- **Password reset:** open `/accounts/password-reset/` from the sign-in page.
  In development the reset email is printed in the terminal (console email
  backend). Set the `EMAIL_*` variables in `.env` to send real email.
- **Account deletion:** open Settings → Delete account. The current password
  and an explicit confirmation are required, and the deletion is permanent.
- **CSV export:** open Progress and choose **Export CSV**, or use
  `/diary/export/` directly. The export includes meal items and water logs for
  the signed-in user.

## Food discovery and barcode capture

These are the first deterministic steps of the AI plan. None of them needs an
external model; every result comes from the food table or an explicitly labelled
source.

- **Smart search:** the food library and add-food screen use synonym expansion
  and typo tolerance. "chapati" finds roti, "yogurt" finds curd, and "panner"
  suggests paneer.
- **Autocomplete:** `GET /foods/suggest/?q=…` returns up to eight JSON matches
  for the search inputs. It is public and read-only.
- **Recently logged:** the add-food screen lists the foods you logged most
  recently, newest first.
- **Favourite foods:** use the star on the food list or the button on a food
  detail page. Favourites are used by the suggestion ranking.
- **Suggested foods:** the add-food screen ranks foods by meal history,
  favourites, protein, and the calories left today. Foods matching your
  free-text allergies or disliked foods are hidden.
- **Barcode scanner:** open **Add food** → **Scan barcode**. The browser scans
  with `BarcodeDetector` where available, and manual entry always works. A
  match takes over the dialog with a nutrition card (calories, protein, carbs,
  fat, fibre, serving) before anything is logged. **Log this food** then opens
  the normal portion-confirmation screen for the meal you were adding to. A
  miss asks Open Food Facts for a preview, clearly labelled as community data
  and marked **Search by name**; it is never saved without confirmation.
- **Sample barcodes:** the seed data uses the EAN "internal use" prefix
  `200…`, so they cannot collide with retail products:
  - `2000000000017` — Toned milk
  - `2000000000024` — Masala chai
  - `2000000000031` — Sweet lassi

The scanner needs a secure context (`https://` or `localhost`) to access the
camera. If the camera is blocked, manual entry and search still work.

## Indian Nutrient Databank (INDB) import

The project includes an idempotent importer for the [Indian Nutrient Databank
(INDB / IFCT 2017)](https://github.com/lindsayjaacks/Indian-Nutrient-Databank-INDB-),
which contains over 1,000 Indian dishes with per-100 g nutrition values.

1. Download `INDB.xlsx` from the INDB GitHub repository.
2. Install dependencies: `pip install -r requirements.txt`
3. Run: `python manage.py import_indb --file path/to/INDB.xlsx`

The command matches dishes by name with `update_or_create`, so existing seeded
foods and barcodes remain intact. Use `--dry-run` to preview without writing,
and `--limit` to import a subset for testing.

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
