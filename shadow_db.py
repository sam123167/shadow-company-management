import os, shutil, sqlite3, hashlib, hmac, secrets, json
from datetime import datetime, timezone
from pathlib import Path
from shadow_security import hash_password

PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = os.getenv("SHADOW_DB_PATH", str(PROJECT_DIR / "shadow.db"))
DATABASE_URL = os.getenv("SHADOW_DATABASE_URL")
POSTGRES_BACKEND = bool(DATABASE_URL)
ALLOWED_TABLES = {"employees","projects","tasks","expenses","board_meetings","clients","audit_logs"}

class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, parameters=()):
        return self.connection.execute(query.replace("?", "%s"), parameters)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()

def get_conn():
    if POSTGRES_BACKEND:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, prepare_threshold=None)
        return PostgresConnection(conn)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn=get_conn()
    if POSTGRES_BACKEND:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users(
          id BIGSERIAL PRIMARY KEY, full_name TEXT NOT NULL, username TEXT UNIQUE NOT NULL,
          email TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL,
          active INTEGER DEFAULT 1, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
          department_id BIGINT, manager_id BIGINT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS employees(
          id BIGSERIAL PRIMARY KEY, employee_name TEXT, department TEXT, job_title TEXT,
          work_email TEXT, created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS projects(
          id BIGSERIAL PRIMARY KEY, project_name TEXT, department TEXT, owner TEXT,
          status TEXT, created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS tasks(
          id BIGSERIAL PRIMARY KEY, task_name TEXT, assignee TEXT, priority TEXT,
          status TEXT, created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS expenses(
          id BIGSERIAL PRIMARY KEY, description TEXT, department TEXT, amount DOUBLE PRECISION,
          status TEXT, created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS board_meetings(
          id BIGSERIAL PRIMARY KEY, meeting_title TEXT, meeting_date TEXT, status TEXT,
          created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS clients(
          id BIGSERIAL PRIMARY KEY, client_name TEXT, contact_email TEXT, phone TEXT,
          status TEXT, created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS departments(
          id BIGSERIAL PRIMARY KEY, name TEXT UNIQUE NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS performance_snapshots(
          id BIGSERIAL PRIMARY KEY, employee_id BIGINT NOT NULL, cycle TEXT NOT NULL,
          final_score DOUBLE PRECISION NOT NULL, task_score DOUBLE PRECISION NOT NULL,
          quality_score DOUBLE PRECISION NOT NULL, okr_score DOUBLE PRECISION NOT NULL,
          collab_score DOUBLE PRECISION NOT NULL, bonus_points DOUBLE PRECISION NOT NULL DEFAULT 0,
          created_by BIGINT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(employee_id, cycle)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS audit_logs(
          id BIGSERIAL PRIMARY KEY, user_id BIGINT, actor_id BIGINT, actor_role TEXT,
          action TEXT NOT NULL, resource_type TEXT, resource_id TEXT, details TEXT,
          details_json TEXT, created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS department_id BIGINT")
        conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS manager_id BIGINT")
        for column, definition in [
            ("actor_id", "BIGINT"), ("actor_role", "TEXT"), ("resource_type", "TEXT"),
            ("resource_id", "TEXT"), ("details_json", "TEXT")
        ]:
            conn.execute(f"ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS {column} {definition}")
        conn.execute("CREATE INDEX IF NOT EXISTS users_manager_id_idx ON users(manager_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS users_department_id_idx ON users(department_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS performance_cycle_idx ON performance_snapshots(cycle)")
        conn.execute("""
        CREATE OR REPLACE FUNCTION shadow_reject_audit_mutation()
        RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION 'Audit logs are append-only';
        END;
        $$ LANGUAGE plpgsql
        """)
        conn.execute("DROP TRIGGER IF EXISTS audit_logs_no_update ON audit_logs")
        conn.execute("DROP TRIGGER IF EXISTS audit_logs_no_delete ON audit_logs")
        conn.execute("""CREATE TRIGGER audit_logs_no_update BEFORE UPDATE ON audit_logs
          FOR EACH ROW EXECUTE FUNCTION shadow_reject_audit_mutation()""")
        conn.execute("""CREATE TRIGGER audit_logs_no_delete BEFORE DELETE ON audit_logs
          FOR EACH ROW EXECUTE FUNCTION shadow_reject_audit_mutation()""")
        conn.commit()
        conn.close()
        return
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, username TEXT UNIQUE NOT NULL, email TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL, active INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS employees(id INTEGER PRIMARY KEY AUTOINCREMENT, employee_name TEXT, department TEXT, job_title TEXT, work_email TEXT, created_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT, department TEXT, owner TEXT, status TEXT, created_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, task_name TEXT, assignee TEXT, priority TEXT, status TEXT, created_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY AUTOINCREMENT, description TEXT, department TEXT, amount REAL, status TEXT, created_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS board_meetings(id INTEGER PRIMARY KEY AUTOINCREMENT, meeting_title TEXT, meeting_date TEXT, status TEXT, created_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY AUTOINCREMENT, client_name TEXT, contact_email TEXT, phone TEXT, status TEXT, created_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS departments(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL);
    CREATE TABLE IF NOT EXISTS performance_snapshots(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      employee_id INTEGER NOT NULL,
      cycle TEXT NOT NULL,
      final_score REAL NOT NULL,
      task_score REAL NOT NULL,
      quality_score REAL NOT NULL,
      okr_score REAL NOT NULL,
      collab_score REAL NOT NULL,
      bonus_points REAL NOT NULL DEFAULT 0,
      created_by INTEGER,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      UNIQUE(employee_id, cycle)
    );
    CREATE TABLE IF NOT EXISTS audit_logs(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, actor_id INTEGER,
      actor_role TEXT, action TEXT NOT NULL, resource_type TEXT, resource_id TEXT,
      details TEXT, details_json TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    # Safe additive migrations for databases created by earlier SHADOW versions.
    existing = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    for col, definition in [("department_id", "INTEGER"), ("manager_id", "INTEGER")]:
        if col not in existing: conn.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
    audit_cols = {r[1] for r in conn.execute("PRAGMA table_info(audit_logs)").fetchall()}
    for col, definition in [("actor_id", "INTEGER"), ("actor_role", "TEXT"), ("resource_type", "TEXT"), ("resource_id", "TEXT"), ("details_json", "TEXT")]:
        if col not in audit_cols: conn.execute(f"ALTER TABLE audit_logs ADD COLUMN {col} {definition}")
    # Prevent ordinary application SQL from editing/deleting audit history.
    conn.executescript("""
    CREATE TRIGGER IF NOT EXISTS audit_logs_no_update BEFORE UPDATE ON audit_logs BEGIN SELECT RAISE(ABORT, 'Audit logs are append-only'); END;
    CREATE TRIGGER IF NOT EXISTS audit_logs_no_delete BEFORE DELETE ON audit_logs BEGIN SELECT RAISE(ABORT, 'Audit logs are append-only'); END;
    """)
    conn.commit(); conn.close()

def create_user(full_name, username, email, password, role):
    conn=get_conn()
    conn.execute("INSERT INTO users(full_name,username,email,password_hash,role) VALUES(?,?,?,?,?)",
                 (full_name,username,email,hash_password(password),role))
    conn.commit(); conn.close()

def authenticate(username,password):
    conn=get_conn()
    row=conn.execute("SELECT * FROM users WHERE username=? AND active=1",(username,)).fetchone()
    conn.close()
    if row:
        import bcrypt
        if bcrypt.checkpw(password.encode(),row["password_hash"].encode()):
            return dict(row)
    return None

def log_audit_event(conn, actor_id, actor_role, action, resource_type, resource_id, details=None):
    payload = details or {}
    conn.execute(
        "INSERT INTO audit_logs(user_id, actor_id, actor_role, action, resource_type, resource_id, details, details_json, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (actor_id, actor_id, actor_role, action, resource_type, str(resource_id), json.dumps(payload, default=str), json.dumps(payload, default=str), datetime.now(timezone.utc).isoformat())
    )

def log_event(user_id, action, details, actor_role=None, resource_type="system", resource_id=""):
    conn=get_conn()
    row=conn.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
    role=actor_role or (row["role"] if row else "unknown")
    log_audit_event(conn, user_id, role, action, resource_type, resource_id, {"message": details})
    conn.commit(); conn.close()

def get_scoped_leaderboard(conn, user, cycle="quarterly"):
    """Return only leaderboard data permitted by the caller's role and reporting scope."""
    role = user["role"]
    if role in {"Chairman", "Board of Directors", "chairman", "board_director"}:
        rows = conn.execute("""
          SELECT COALESCE(d.name, 'Unassigned') AS scope_label, COUNT(p.employee_id) AS staff_count,
                 ROUND(AVG(p.final_score),2) AS avg_score, ROUND(AVG(p.okr_score*100),1) AS avg_okr_pct
          FROM performance_snapshots p JOIN users u ON u.id=p.employee_id
          LEFT JOIN departments d ON d.id=u.department_id
          WHERE p.cycle=?
          GROUP BY d.id,d.name ORDER BY avg_score DESC
        """, (cycle,)).fetchall()
        return [dict(r) for r in rows]
    if role in {"System Administrator", "HR Admin", "hr_admin", "c_suite", "CEO", "CFO", "COO"}:
        rows=conn.execute("""
          SELECT u.id,u.full_name,u.role,d.name AS department,p.cycle,p.final_score,p.task_score,
                 p.quality_score,p.okr_score,p.collab_score,p.bonus_points
          FROM performance_snapshots p JOIN users u ON u.id=p.employee_id
          LEFT JOIN departments d ON d.id=u.department_id
          WHERE p.cycle=? ORDER BY p.final_score DESC
        """, (cycle,)).fetchall()
        return [dict(r) for r in rows]
    if role in {"Manager", "Department Head", "manager"}:
        rows=conn.execute("""
          WITH RECURSIVE reports(id) AS (
            SELECT id FROM users WHERE manager_id=?
            UNION ALL SELECT u.id FROM users u JOIN reports r ON u.manager_id=r.id
          )
          SELECT u.id,u.full_name,u.role,d.name AS department,p.cycle,p.final_score,p.task_score,
                 p.quality_score,p.okr_score,p.collab_score,p.bonus_points
          FROM performance_snapshots p JOIN users u ON u.id=p.employee_id
          LEFT JOIN departments d ON d.id=u.department_id
          WHERE p.cycle=? AND u.id IN (SELECT id FROM reports)
          ORDER BY p.final_score DESC
        """, (user["id"],cycle)).fetchall()
        return [dict(r) for r in rows]
    rows=conn.execute("""
      SELECT u.id,u.full_name,d.name AS department,p.cycle,p.final_score,p.task_score,
             p.quality_score,p.okr_score,p.collab_score,p.bonus_points
      FROM performance_snapshots p JOIN users u ON u.id=p.employee_id
      LEFT JOIN departments d ON d.id=u.department_id
      WHERE p.cycle=? AND u.id=?
    """, (cycle,user["id"])).fetchall()
    return [dict(r) for r in rows]

def save_performance_snapshot(employee_id, cycle, scores, created_by):
    conn=get_conn()
    employee=conn.execute("SELECT id FROM users WHERE id=? AND active=1", (employee_id,)).fetchone()
    if not employee: conn.close(); raise ValueError("Employee account not found or inactive")
    vals=[float(scores[k]) for k in ("task_score","quality_score","okr_score","collab_score")]
    if any(v < 0 or v > 1 for v in vals): conn.close(); raise ValueError("Component scores must be between 0 and 1")
    bonus=float(scores.get("bonus_points",0))
    if bonus < 0 or bonus > 5: conn.close(); raise ValueError("Bonus must be between 0 and 5")
    score=min(100,100*(.35*vals[0]+.30*vals[1]+.20*vals[2]+.15*vals[3])+bonus)
    conn.execute("""INSERT INTO performance_snapshots(employee_id,cycle,final_score,task_score,quality_score,okr_score,collab_score,bonus_points,created_by)
      VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(employee_id,cycle) DO UPDATE SET final_score=excluded.final_score,
      task_score=excluded.task_score,quality_score=excluded.quality_score,okr_score=excluded.okr_score,
      collab_score=excluded.collab_score,bonus_points=excluded.bonus_points,created_by=excluded.created_by,created_at=CURRENT_TIMESTAMP""",
      (employee_id,cycle,score,*vals,bonus,created_by))
    creator=conn.execute("SELECT role FROM users WHERE id=?", (created_by,)).fetchone()
    creator_role=creator["role"] if creator else "unknown"
    log_audit_event(conn,created_by,creator_role,"PERFORMANCE_SNAPSHOT_SAVED","performance_snapshot",f"{employee_id}:{cycle}",{"final_score":score,"cycle":cycle})
    conn.commit(); conn.close()
    return score

def list_rows(table):
    if table not in ALLOWED_TABLES: raise ValueError("Invalid table")
    conn=get_conn()
    rows=[dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id DESC").fetchall()]
    conn.close(); return rows

def add_row(table, values, user_id):
    if table not in ALLOWED_TABLES or table=="audit_logs": raise ValueError("Invalid table")
    allowed = {
      "employees":{"employee_name","department","job_title","work_email"},
      "projects":{"project_name","department","owner","status"},
      "tasks":{"task_name","assignee","priority","status"},
      "expenses":{"description","department","amount","status"},
      "board_meetings":{"meeting_title","meeting_date","status"},
      "clients":{"client_name","contact_email","phone","status"}
    }
    if not set(values).issubset(allowed[table]): raise ValueError("Invalid fields")
    cols=list(values.keys())
    sql=f"INSERT INTO {table} ({','.join(cols)},created_by) VALUES ({','.join(['?']*len(cols))},?)"
    conn=get_conn(); conn.execute(sql,tuple(values.values())+(user_id,)); conn.commit(); conn.close()
    log_event(user_id,"RECORD_CREATED",f"Created record in {table}")

def update_status(table, record_id, status, user_id):
    if table not in {"expenses"}: raise ValueError("Status update not allowed")
    conn=get_conn(); conn.execute("UPDATE expenses SET status=? WHERE id=?",(status,record_id)); conn.commit(); conn.close()
    log_event(user_id,"EXPENSE_DECISION",f"Expense {record_id}: {status}")

def delete_row(table, record_id, user_id):
    if table not in {"employees","projects","tasks","expenses","board_meetings","clients"}: raise ValueError("Delete not allowed")
    conn=get_conn(); conn.execute(f"DELETE FROM {table} WHERE id=?",(record_id,)); conn.commit(); conn.close()
    log_event(user_id,"RECORD_DELETED",f"Deleted record {record_id} from {table}")

def backup_database():
    if POSTGRES_BACKEND:
        raise RuntimeError("Use Supabase's managed backup tools for the PostgreSQL database.")
    backup_dir = PROJECT_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    target=str(backup_dir / f"shadow_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
    src=get_conn()
    dest=sqlite3.connect(target)
    src.backup(dest)
    dest.close(); src.close()
    return target

def restore_database(source):
    if POSTGRES_BACKEND:
        raise RuntimeError("SQLite backup files cannot restore a PostgreSQL database. Use Supabase's managed recovery tools.")
    if not os.path.exists(source): raise FileNotFoundError(source)
    # Validate integrity and expected core tables before touching the active database.
    test=sqlite3.connect(source)
    try:
        integrity=test.execute("PRAGMA integrity_check").fetchone()[0]
        names={r[0] for r in test.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        test.close()
    if integrity != "ok": raise ValueError("Backup failed SQLite integrity validation.")
    if not {"users","employees","audit_logs"}.issubset(names):
        raise ValueError("This file is not a valid SHADOW backup.")
    # Always create a pre-restore safety backup of the current live database.
    safety_copy=backup_database()
    shutil.copy2(source,DB_PATH)
    # Apply additive migrations to backups created by older SHADOW versions.
    init_db()
    return safety_copy
