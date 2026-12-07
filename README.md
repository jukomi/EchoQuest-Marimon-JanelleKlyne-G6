# EchoQuest

A web application for tracking sachet-plastic avoidance and public-transport carbon savings among Filipino university students.

- **Developer**: Janelle Klyne R. Marimon
- **Course & Section**: CSIT327 - IM2 | Section G6
- **School**: Cebu Institute of Technology - University
- **Repository**: https://github.com/jukomi/EchoQuest-Marimon-JanelleKlyne-G6

---

## Core Feature: Quest Logger (Vertical Slice + PD3 Hardening)

The Quest Logger feature is implemented end-to-end across all layers and hardened for validation, access control, data integrity, and automated testing:

1. **Database (Supabase / PostgreSQL with SQLite local fallback)**:
   - `ActivityType`: Table of loggable habits (single-use sachets, jeepney, tricycle, bus, LRT/MRT) with per-log and daily caps and database `CheckConstraint`s.
   - `EmissionFactor`: Versioned conversion factors based on Philippine studies (GAIA, UNEP, DENR, DOTr).
   - `HabitLog`: Stores user logs with quantity, date, optional notes/photo proof, and computed savings (`plastic_saved_g`, `co2_saved_kg`).

2. **Backend (Django)**:
   - CRUD views (`log_list_view`, `log_create_view`, `log_detail_view`, `log_update_view`, `log_delete_view`) protected with `@login_required`, `@role_required`, `get_object_or_404`, and `transaction.atomic()`.
   - `HabitLogForm` with server-side validation for positive numbers, integer sachet counts, single-log caps, daily limits, 7-day date restrictions, JPG/PNG image format and 5 MB size checks, and active emission factor checks.
   - Custom `403`, `404`, and `500` error pages.

3. **Frontend (Django Templates + Bootstrap 5)**:
   - `templates/accounts/log_list.html`: Table of habit logs with total savings cards.
   - `templates/accounts/log_form.html`: Form to add or edit habit logs.
   - `templates/accounts/log_detail.html`: View details, notes, proof image, and savings breakdown.
   - `templates/accounts/log_confirm_delete.html`: Delete confirmation page.
   - Student & Admin Dashboards updated with live savings metrics.

---

## Setup and Running Locally

1. Clone the repo:
   ```bash
   git clone https://github.com/jukomi/EchoQuest-Marimon-JanelleKlyne-G6.git
   cd EchoQuest-Marimon-JanelleKlyne-G6
   ```

2. Create virtual environment and install packages:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Setup `.env` file (see `.env.example`):
   ```ini
   SECRET_KEY=your-secret-key
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   DB_NAME=postgres
   DB_USER=postgres.yourprojectref
   DB_PASSWORD=your-db-password
   DB_HOST=your-supabase-pooler-host
   DB_PORT=5432
   ```
   *(If `DB_HOST` is left empty, Django automatically falls back to local `db.sqlite3` so development can continue if Supabase is paused.)*

4. Run migrations and seed default data:
   ```bash
   python manage.py migrate
   python manage.py seed_data
   ```

5. Run server:
   ```bash
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

---

## Running Automated Tests

Run the full Django test suite with:

```bash
python manage.py test
```

Or run only the `accounts` app tests with verbose output:

```bash
python manage.py test accounts -v 2
```

Tests automatically use an isolated SQLite test database and verify valid/invalid Quest Logger submissions, business rules (`BR-10` to `BR-15`, `BR-17`, `BR-21`), authentication guards, role restrictions (`403`), cross-user record protection (`403`), and `404` handling.

---

## Database Recovery (Supabase)

Free-tier Supabase projects pause after inactivity. To recover:

1. **If paused (within the restore window)**:
   - Open the [Supabase Dashboard](https://supabase.com/dashboard), select the `echoquest` project, and click **Restore project**.
   - Wait 1–2 minutes until the project status is **Active**.
2. **If deleted or past the restore window**:
   - Create a new Supabase project and copy the **Session pooler** connection details from **Connect**.
   - Update only `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in `.env` (never commit `.env`).
3. **Rebuild schema, reference data, and accounts**:
   ```bash
   python manage.py migrate
   python manage.py seed_data
   python manage.py createsuperuser
   ```
4. **Temporary offline/local fallback**:
   - Leave `DB_HOST=` empty in `.env`, then run `python manage.py migrate` and `python manage.py seed_data` to run against local `db.sqlite3` until Supabase is back online.

---

## Test Accounts

- **Admin**: `admin@echoquest.ph` | `AdminPass123!`
- **Student**: `student@cit.edu` | `StudentPass123!`

---

## Git Branches

- `main`: Stable release branch (no direct commits)
- `develop`: Integration branch
- PD2: `feature/habit-models-and-factors`, `feature/quest-logger-ui`
- PD3: `fix/db-fallback-and-iss01`, `hardening/access-control-and-integrity`, `test/quest-logger-hardening-tests`
