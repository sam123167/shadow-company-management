# SHADOW — Company Management System

A Python + Streamlit company-management MVP with role-aware portals, operational records, audit events, KPI snapshots and local database backup/restore.

## Upgrade in this release
- Added structured audit fields: actor ID/role, action, resource type/ID, JSON details and UTC timestamp.
- Added append-only SQLite triggers that reject ordinary application-level audit updates/deletes.
- Added department and manager relationships (`users.department_id`, `users.manager_id`) with an Administration UI to maintain them.
- Added persisted performance snapshots by monthly, quarterly or annual cycle.
- Added role-scoped leaderboard retrieval: Board sees department aggregates only; managers see direct and indirect reports; employees see their own record; HR/system roles can administer records.
- Added bonus reason requirement in the UI and audit event for performance calibration.
- Tightened the System Administrator role: it can administer accounts, organization structure and security logs but does not automatically receive access to confidential Board, Finance, HR or employee business data.
- Preserved existing SQLite databases using additive schema migrations at startup.

## Included modules
- Overview dashboard
- Board governance meeting/resolution records
- Executive overview
- Operations: projects and tasks
- Finance: expenses and approval example
- HR & People directory
- Employee workspace
- Clients & Sales directory
- Performance KPI snapshots and scoped leaderboard
- Administration: user creation, organization structure, audit log, backup and restore

## Run locally (Windows)
1. Install Python 3.10 or newer.
2. Extract the ZIP and open a terminal in the project folder.
3. Create and activate a virtual environment:
   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
4. Install packages: `pip install -r requirements.txt`
5. Start: `streamlit run app.py`
6. Open the local URL and use **Initial setup** to create the first administrator account. Use a unique password of at least 12 characters.

## Deploy with persistent Supabase storage
The app uses local SQLite by default for development. For cloud deployment, configure a Supabase PostgreSQL database before launching the app; the schema is initialized automatically on startup.

1. Create a Supabase project and open **Connect**. Copy a PostgreSQL connection string, preferably the **Transaction pooler** URI when deploying on Streamlit Community Cloud. Require SSL.
2. Deploy this GitHub repository from [Streamlit Community Cloud](https://share.streamlit.io/), using branch `main` and main file `app.py`.
3. In the Streamlit app settings, add this secret and replace the value with the Supabase connection string:
   ```toml
   SHADOW_DATABASE_URL = "postgresql://..."
   ```
4. Restart the app. It should show the initial administrator setup screen; create a new administrator for the cloud database.
5. Use Supabase's managed backup and recovery controls. The app's SQLite file backup/restore controls are intentionally unavailable when connected to PostgreSQL.

Keep the connection string in Streamlit Secrets only. Never commit it, add it to GitHub Actions logs, or expose it in the repository. The deployed PostgreSQL database starts empty; the app does not import records from an existing local `shadow.db`.

## Set up reporting lines for the leaderboard
1. Sign in as System Administrator.
2. Open Administration → Organization structure.
3. Create the required departments.
4. Assign each account to a department and choose its reporting manager.
5. HR, Department Heads or Managers can then save performance snapshots for their authorized scope.

The score formula currently uses the Individual Contributor weights from your specification: task/SLA 35%, quality 30%, OKR 20%, collaboration 15%, plus a 0–5 manager bonus, capped at 100. This is a first persisted scoring workflow, not yet the full priority-weighted scoring/fairness engine.

## Publish on GitHub and Streamlit
1. Create a **private** GitHub repository.
2. Do not upload `shadow.db`, `backups/`, `.env`, or `.streamlit/secrets.toml`.
3. In this folder run:
   ```bash
   git init
   git add .
   git commit -m "Upgrade SHADOW company management system"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/shadow-company-management.git
   git push -u origin main
   ```
4. Sign in at https://share.streamlit.io/ using GitHub, create an app, select the repository, branch `main`, and main file `app.py`.
5. Add any future credentials through Streamlit Secrets, never in source code.

## Important limitations — do not use as-is for sensitive production data
This is an upgraded academic/demo MVP, not a complete audited ERP. The following still require implementation and security testing: managed PostgreSQL, true row-level access policies across every module, MFA, verified password reset, rate limiting/lockout, secure file/document vault, board voting and e-signatures, payroll/accounting, leave/attendance, vendor/procurement, OKRs and risk registers, full priority-weighted KPI calculations, fairness calibration/disputes, encrypted off-site scheduled backups, restore approval workflow and monitoring.

Audit triggers prevent ordinary SQL updates/deletes but cannot make a database tamper-proof against its owner. Production audit records should be forwarded to an external write-restricted logging service. Streamlit Cloud local disk is not durable storage; use managed PostgreSQL and external encrypted object storage for production data and backups. The included manual SQLite backup/restore is for local demo use only.

## Roles
Chairman, Board of Directors, Company Secretary, CEO, CFO, COO, Department Head, Manager, HR Admin, Finance Team, Approving Manager, Employee, System Administrator.
