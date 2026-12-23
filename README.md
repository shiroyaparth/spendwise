# SpendWise: Personal Expense Intelligence System

SpendWise is a personal finance web app built with **Flask** and **PostgreSQL**. Record income and
expenses, set monthly budgets, explore spending with charts, filter your records and export them to CSV.

> Built as a learning project to understand Flask (application factory, blueprints, Jinja2,
> Flask-SQLAlchemy, Flask-Migrate, Flask-WTF) by building a real application.

## Features

- **Dashboard**: total income, total expenses, balance, savings %, recent transactions, highest
  spending category, category chart, and budget alerts. All numbers come from PostgreSQL.
- **Transactions**: add, edit and delete income and expense records with server-side validation.
- **Categories**: default expense and income categories, seeded with one command.
- **Budgets**: overall and per-category monthly budgets with utilization, remaining amount, a warning
  at 80% and an alert when exceeded.
- **Analytics** (Chart.js): monthly income vs expense, category doughnut, daily spending.
- **Filters and reports**: search by title, filter by type, category and date range, export the
  filtered result as CSV.

## Tech stack

| Area | Tools |
|---|---|
| Backend | Python, Flask, Blueprints, application factory |
| Database | PostgreSQL, Psycopg 3, Flask-SQLAlchemy (SQLAlchemy 2.0), Flask-Migrate |
| Forms and security | Flask-WTF (validation, CSRF), parameterized ORM queries |
| Frontend | Jinja2, Bootstrap 5, JavaScript, Chart.js |
| Tests | pytest |

## Project structure

```text
SpendWise/
├── app/
│   ├── __init__.py          # create_app() application factory
│   ├── extensions.py        # db, migrate, csrf
│   ├── commands.py          # flask seed-categories
│   ├── errors.py            # custom error pages
│   ├── forms.py             # TransactionForm, BudgetForm
│   ├── models/              # Category, Transaction, Budget
│   ├── routes/              # main, transactions, budgets, analytics blueprints
│   ├── services/            # dashboard, analytics, budget, transaction logic
│   ├── templates/
│   └── static/              # css, js
├── migrations/              # Alembic migrations (commit this folder)
├── tests/                   # pytest test suite
├── config.py
├── run.py
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── README.md
```

## Setup (Windows, PowerShell)

### 1. Prerequisites

- Python 3.11 or newer
- PostgreSQL running locally on port 5432

### 2. Clone and create a virtual environment

```powershell
git clone <your-repository-url> SpendWise
cd SpendWise
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks the activation script:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 3. Configure environment variables

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Open `.env`, paste the generated value as `SECRET_KEY`, and set `DB_PASSWORD` to your PostgreSQL
password. Never commit `.env`.

### 4. Create the database

```powershell
psql -U postgres -h localhost -c "CREATE DATABASE spendwise_db;"
```

### 5. Create tables and seed categories

```powershell
flask --app run db upgrade
flask --app run seed-categories
```

### 6. Run the app

```powershell
flask --app run run --debug
```

Open http://127.0.0.1:5000

## Running the tests

Tests use a **separate database** and never touch your development data.

```powershell
psql -U postgres -h localhost -c "CREATE DATABASE spendwise_test_db;"
pip install -r requirements-dev.txt
python -m pytest -v
```

The test database name must contain `test`; otherwise pytest refuses to start.

## Routes

| Method | URL | Purpose |
|---|---|---|
| GET | `/` | Dashboard (`?period=all` or `month`) |
| GET | `/transactions/` | List with filters (`q`, `type`, `category_id`, `start_date`, `end_date`) |
| GET | `/transactions/export` | CSV export (same filters) |
| GET, POST | `/transactions/add` | Add transaction |
| GET, POST | `/transactions/<id>/edit` | Edit transaction |
| POST | `/transactions/<id>/delete` | Delete transaction |
| GET, POST | `/budgets/` | List and set budgets (`?month=YYYY-MM`) |
| POST | `/budgets/<id>/delete` | Delete budget |
| GET | `/analytics/` | Charts page (`?month=YYYY-MM`) |
| GET | `/analytics/data/monthly`, `/categories`, `/daily` | JSON for charts |

## Design notes

- Money is stored as `NUMERIC(12, 2)` and handled as `Decimal`, never `float`
  (floats are used only to feed Chart.js).
- Database constraints (positive amounts, valid types, one budget per month and category) back up
  the form validation.
- Business logic lives in `app/services/`; routes only read input, call services and render.
- CSV export neutralizes spreadsheet formula injection and includes a UTF-8 BOM for Excel.
- Unexpected errors show a generic page; details go to the server log only.

## Known limitations

- Single user: there is **no authentication**. Do not expose this app to the internet.
- Currency formatting is fixed to INR (`₹`).
- Transactions list has no pagination yet.
- The built-in Flask server is for development only.

## Possible improvements

- User accounts and per-user data
- Pagination and keeping filters after edit or delete
- Recurring transactions
- Multi-currency support

## Deployment (Render)

1. Push the repository to GitHub (never commit `.env`).
2. Create a PostgreSQL database on Render and copy its **Internal Database URL**.
3. Create a Web Service from the repository:
   - Build command: `pip install -r requirements.txt`
   - Start command:
     `flask --app run db upgrade && flask --app run seed-categories && gunicorn --config gunicorn.conf.py run:app`
   - Health check path: `/healthz`
4. Set environment variables:

| Variable | Purpose |
|---|---|
| `APP_ENV` | `production` |
| `SECRET_KEY` | Random string, at least 32 characters |
| `DATABASE_URL` | Render Internal Database URL |
| `PYTHON_VERSION` | e.g. `3.12.8` |
| `REGISTRATION_ENABLED` | `0` closes `/register` |
| `TRUSTED_PROXY_COUNT` | Number of reverse proxies in front of the app (default `1` in production) |

5. Register your account at `/register`, then set `REGISTRATION_ENABLED=0` if you do not want others to sign up.

Note: Render's free PostgreSQL expires after 30 days and free web services spin down when idle.
Back up your data (`pg_dump`) or use a paid database for anything you care about.

## Known limitations

- Accounts use username and password only: there is no email, email verification or password reset.
- Registration is open unless `REGISTRATION_ENABLED=0`; the rate limiter is per-process and in-memory.
- Categories are shared by all users; there are no custom categories.
- No account deletion or admin panel yet.
- Currency formatting is fixed to INR (`₹`).
- Transactions list has no pagination yet.
