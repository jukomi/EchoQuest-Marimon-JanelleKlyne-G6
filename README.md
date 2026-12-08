# EchoQuest

A web application for tracking sachet-plastic avoidance and public-transport carbon savings among Filipino university students in Cebu.

- **Live Deployment**: https://echoquest-marimon-janelleklyne-g6.onrender.com
- **GitHub Repository**: https://github.com/jukomi/EchoQuest-Marimon-JanelleKlyne-G6
- **Final SRS/SDD**: [docs/EchoQuest-Marimon-JanelleKlyne-G6-SRS.pdf](docs/EchoQuest-Marimon-JanelleKlyne-G6-SRS.pdf)
- **Design System**: [DESIGN.md](DESIGN.md)
- **Developer**: Janelle Klyne R. Marimon
- **Course & Section**: CSIT327 - IM2 | Section G6
- **School**: Cebu Institute of Technology - University

> **Note on free-tier hosting**: Render's free web service spins down after inactivity; the first request after a pause may take ~30–50 seconds while the container wakes up.

---

## Implemented Features (`F-01` – `F-09`)

- **F-01 Account & Authentication**: Custom email-based `User` model (`STUDENT` / `ADMIN` roles), registration, login with 5-attempt / 15-minute lockout (`BR-05`), logout, Change Password, and Password Reset.
- **F-02 Profile Management**: View/edit display name, full name, school, profile photo (`BR-15`: JPG/PNG, max 5 MB), leaderboard opt-in toggle, and earned badges.
- **F-03 Quest Logger**: Full CRUD (`log_list`, `log_create`, `log_detail`, `log_update`, `log_delete`) for single-use sachets avoided and Cebu public transport (**Jeepney**, **Tricycle**, **Bus**, **Cebu BRT**), with per-log/daily caps, 7-day date rules, proof photo validation, and `transaction.atomic()`.
- **F-04 Impact Calculation Engine**: Automatically resolves the versioned `EmissionFactor` effective on `log_date` and stores computed `plastic_saved_g` and `co2_saved_kg` rounded to 3 decimals (`BR-17`–`BR-21`).
- **F-05 Impact Dashboard**: Live personal KPIs, `7d | 30d | All` date-range filter, and two Chart.js charts (bar chart and category breakdown doughnut).
- **F-06 Bayanihan Community Quests**: Campus-wide challenges (`CommunityQuest`, `QuestParticipant`) with one-click join and live collective progress bars computed from participants' qualifying logs.
- **F-07 Achievement & Badge System**: Automatic milestone badges (`Badge`, `UserBadge`, `accounts/badges.py`) awarded on log count, plastic/CO₂ totals, streaks, and quest completion (never revoked on edit/delete per `BR-31`).
- **F-08 Community Leaderboard**: Opted-in active students ranked by Plastic Saved or CO₂ Reduced with shared ranks on ties and display names only (`BR-33`, `BR-34`).
- **F-09 Administration Console**: Role-restricted Admin Dashboard (`/dashboard/admin/`) plus Django Admin (`/admin/`) for managing activity types, emission factors, quests, badges, and user accounts.
- **UI & Hardening**: Minimalist Academic `#283618` theme ([DESIGN.md](DESIGN.md)), Night Mode, responsive sidebar/offcanvas drawer, custom `403`/`404`/`500` error pages, 10 PostgreSQL `CheckConstraint`s, and 21 automated tests.

---

## Test Accounts

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@echoquest.ph` | `AdminPass123!` |
| **Student** | `student@cit.edu` | `StudentPass123!` |

*(Test accounts only — intended for evaluation and grading.)*

---

## Deployment Steps (Render + Supabase)

EchoQuest is deployed from the `main` branch on **Render** using hosted **Supabase PostgreSQL** and **Supabase Storage (S3)**.

1. **Database (Supabase PostgreSQL)**:
   - Created a Supabase project (`ap-northeast-2`) and retrieved the **Session Pooler** connection settings (`aws-1-ap-northeast-2.pooler.supabase.com`, port `5432`, SSL required) for IPv4 compatibility with Render.
2. **Persistent Media Storage (Supabase Storage S3)**:
   - Created a Storage bucket (`echoquest-media`) and generated S3 Access Keys under **Storage → S3**.
   - Configured `django-storages[s3]` + `boto3` in `config/settings.py` so uploaded profile and proof photos persist across redeploys.
3. **Production Configuration (`deploy/production-settings`)**:
   - Configured `DEBUG=False`, env-driven `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` (auto-including `RENDER_EXTERNAL_HOSTNAME`), WhiteNoise (`CompressedManifestStaticFilesStorage`), HTTPS/cookie/HSTS security headers, and `gunicorn`.
   - Added `build.sh` (installs requirements, runs `collectstatic --noinput`, `migrate --noinput`, and `seed_data`), `Procfile`, and `.python-version` (`3.12.8`).
   - Verified `python manage.py check --deploy` passes with 0 errors and 0 warnings.
4. **Render Web Service**:
   - Connected GitHub repository `jukomi/EchoQuest-Marimon-JanelleKlyne-G6` on branch `main` (Region: Singapore, Free tier).
   - Set **Build Command** to `./build.sh` and **Start Command** to `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2`.
   - Added environment variables (`SECRET_KEY`, `DEBUG=False`, `DB_*`, `SUPABASE_S3_*`) in Render's dashboard (never committed to Git).
   - Verified live HTTPS site in an incognito window (Student & Admin login, Quest Logger CRUD, static CSS/logos, and custom `404` page).

---

## Setup and Running Locally

1. Clone the repository:
   ```bash
   git clone https://github.com/jukomi/EchoQuest-Marimon-JanelleKlyne-G6.git
   cd EchoQuest-Marimon-JanelleKlyne-G6
   ```

2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Create a `.env` file based on `.env.example` (set `DEBUG=True` locally).
   *(Leaving `DB_HOST=` empty automatically falls back to local `db.sqlite3`.)*

4. Apply migrations and seed reference data:
   ```bash
   python manage.py migrate
   python manage.py seed_data
   ```

5. Start the development server:
   ```bash
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/`.

---

## Running Automated Tests

```bash
python manage.py test accounts.test_hardening -v 2
```

Tests run against an isolated SQLite test database and verify Quest Logger validation, business rules (`BR-10`–`BR-15`, `BR-17`, `BR-21`), authentication guards, role restrictions (`403`), cross-user protection (`403`), and custom `404` handling.

---

## Supabase Keep-Alive & Database Recovery

Free-tier Supabase projects pause after 7 days of inactivity.
- **Prevent pausing before demos/grading**: Log in to the live Render app or open the Supabase Dashboard at least once every few days so the database stays active.
- **If paused**: Open the [Supabase Dashboard](https://supabase.com/dashboard) → select the project → click **Restore project** and wait 1–2 minutes until status is **Active**.
- **If rebuilding from scratch**: Create a new Supabase project, update `DB_*` in Render Environment Variables (and local `.env`), and trigger a redeploy (Render's `./build.sh` automatically runs `migrate` and `seed_data`).

---

## Git Branches

- `main`: Production release branch deployed on Render (no direct commits)
- `develop`: Integration branch
- PD2: `feature/habit-models-and-factors`, `feature/quest-logger-ui`
- PD3: `fix/db-fallback-and-iss01`, `hardening/access-control-and-integrity`, `test/quest-logger-hardening-tests`
- PD4: `feature/ui-auth-redesign`, `deploy/production-settings`, `docs/final-srs-and-readme`
