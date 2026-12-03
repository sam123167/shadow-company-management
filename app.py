import os
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

try:
    database_url = st.secrets.get("SHADOW_DATABASE_URL")
except StreamlitSecretNotFoundError:
    database_url = None
if database_url:
    os.environ["SHADOW_DATABASE_URL"] = str(database_url)

from shadow_db import init_db, get_conn, create_user, authenticate, log_event, list_rows, add_row, update_status, delete_row, backup_database, restore_database, get_scoped_leaderboard, save_performance_snapshot, POSTGRES_BACKEND
from shadow_security import ROLE_PAGES, can_access, require_role, hash_password

st.set_page_config(page_title="SHADOW | Company Management", page_icon="🛡️", layout="wide")
init_db()

def inject_style():
    st.markdown("""
    <style>
    .stApp { background: #f5f7fb; }
    [data-testid="stSidebar"] { background: #111827; }
    [data-testid="stSidebar"] * { color: #f9fafb !important; }
    .hero { padding: 1.25rem 1.5rem; border-radius: 16px; background: linear-gradient(120deg,#101827,#263b5c); color:white; margin-bottom:1rem; }
    .hero h1 { color:white; margin:0; }
    .muted { color:#64748b; }
    </style>
    """, unsafe_allow_html=True)

inject_style()

if "user" not in st.session_state:
    st.session_state.user = None

def login_screen():
    st.markdown('<div class="hero"><h1>🛡️ SHADOW</h1><p>Enterprise Company Management System</p></div>', unsafe_allow_html=True)
    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("One platform. Every department.")
        st.write("Governance • People • Finance • Operations • Performance • Security")
        st.info("For the first run, create the initial administrator account using the setup form.")
        if not POSTGRES_BACKEND:
            st.warning("Using local SQLite storage. For persistent cloud storage, configure SHADOW_DATABASE_URL with a Supabase PostgreSQL connection string.")
    with right:
        tab1, tab2 = st.tabs(["Sign in", "Initial setup"])
        with tab1:
            username = st.text_input("Username", key="login_user")
            password = st.text_input("Password", type="password", key="login_pass")
            if st.button("Sign in", type="primary", use_container_width=True):
                user = authenticate(username, password)
                if user:
                    st.session_state.user = user
                    log_event(user["id"], "LOGIN", "Successful login")
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
        with tab2:
            st.caption("Use this only when the database has no users.")
            conn = get_conn()
            count = conn.execute("SELECT COUNT(*) AS count FROM users").fetchone()["count"]
            conn.close()
            if count:
                st.warning("An account already exists. Ask an administrator to create additional accounts.")
            else:
                name = st.text_input("Administrator full name")
                uname = st.text_input("Administrator username")
                email = st.text_input("Email address")
                p1 = st.text_input("Create password", type="password")
                p2 = st.text_input("Confirm password", type="password")
                if st.button("Create first administrator", type="primary"):
                    if not all([name, uname, email, p1]) or p1 != p2 or len(p1) < 12:
                        st.error("Complete all fields, use matching passwords of at least 12 characters.")
                    else:
                            try:
                                create_user(name, uname, email, p1, "System Administrator")
                                st.success("Administrator created. Sign in from the first tab.")
                            except Exception as exc:
                                st.error(f"Could not create administrator: {exc}")

if not st.session_state.user:
    login_screen()
    st.stop()

user = st.session_state.user
role = user["role"]
with st.sidebar:
    st.markdown("## 🛡️ SHADOW")
    st.caption("Enterprise Management")
    st.write(f"**{user['full_name']}**")
    st.caption(role)
    pages = [p for p in ROLE_PAGES if can_access(role, p)]
    page = st.radio("NAVIGATION", pages, label_visibility="visible")
    st.divider()
    if st.button("Sign out", use_container_width=True):
        log_event(user["id"], "LOGOUT", "User signed out")
        st.session_state.user = None
        st.rerun()

st.markdown(f'<div class="hero"><h1>{page}</h1><p>Welcome to your secure SHADOW workspace</p></div>', unsafe_allow_html=True)

def metric_cards():
    conn = get_conn()
    employees = conn.execute("SELECT COUNT(*) AS count FROM employees").fetchone()["count"]
    projects = conn.execute("SELECT COUNT(*) AS count FROM projects").fetchone()["count"]
    tasks = conn.execute("SELECT COUNT(*) AS count FROM tasks").fetchone()["count"]
    expenses = conn.execute("SELECT COALESCE(SUM(amount),0) AS total FROM expenses").fetchone()["total"]
    conn.close()
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Employees", employees)
    c2.metric("Projects", projects)
    c3.metric("Tasks", tasks)
    c4.metric("Recorded expenses", f"₹{expenses:,.2f}")

def table_page(table, title, columns, allow_add=True, allow_delete=False, role_needed=None):
    st.subheader(title)
    rows = list_rows(table)
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info("No records yet. Add the first record below.")
    if allow_add:
        with st.expander("＋ Add new record"):
            values = {}
            with st.form(f"add_{table}"):
                cols = st.columns(2)
                for i, (key, label, typ) in enumerate(columns):
                    with cols[i % 2]:
                        values[key] = st.text_area(label) if typ == "text" else st.number_input(label, min_value=0.0, step=100.0) if typ == "number" else st.text_input(label)
                submitted = st.form_submit_button("Save record", type="primary")
            if submitted:
                if any(str(v).strip()=="" for v in values.values()):
                    st.error("Please complete every field.")
                else:
                    add_row(table, values, user["id"])
                    st.success("Record saved.")
                    st.rerun()
    if allow_delete and rows:
        with st.expander("Delete a record"):
            ids = [str(r["id"]) for r in rows]
            selected = st.selectbox("Record ID", ids, key=f"del_{table}")
            if st.button("Delete selected record", key=f"delete_btn_{table}"):
                delete_row(table, int(selected), user["id"])
                st.warning("Record deleted.")
                st.rerun()

if page == "Overview":
    metric_cards()
    st.subheader("Your management workspace")
    st.write("Use the navigation menu to open the portals permitted for your role.")
    st.info("Dashboard figures are based on records entered into this SHADOW instance.")
elif page == "Board Governance":
    require_role(role, ["Chairman", "Board of Directors", "Company Secretary"])
    st.subheader("Board Governance Portal")
    table_page("board_meetings", "Board meetings and resolutions", [
        ("meeting_title","Meeting / resolution title","text"),
        ("meeting_date","Meeting date (YYYY-MM-DD)","text"),
        ("status","Status (Draft / For Vote / Approved)","text")
    ], allow_delete=role in ["Chairman","Company Secretary"])
    st.caption("Upload board packs and manage confidential document workflows in the next implementation phase.")
elif page == "Executive Dashboard":
    require_role(role, ["Chairman","Board of Directors","CEO","CFO","COO"])
    metric_cards()
    st.subheader("Strategic oversight")
    st.write("Use this area for OKRs, risk indicators, company-wide P&L summaries and executive reporting.")
elif page == "Operations":
    require_role(role, ["CEO","COO","Department Head","Manager"])
    table_page("projects", "Projects", [
        ("project_name","Project name","text"),("department","Department","text"),
        ("owner","Project owner","text"),("status","Status","text")
    ], allow_delete=role in ["CEO","COO"])
    table_page("tasks", "Tasks", [
        ("task_name","Task name","text"),("assignee","Assigned employee","text"),
        ("priority","Priority","text"),("status","Status","text")
    ], allow_delete=role in ["CEO","COO","Department Head"])
elif page == "Finance":
    require_role(role, ["CFO","Finance Team","Approving Manager"])
    table_page("expenses", "Expenses and purchase requests", [
        ("description","Description","text"),("department","Department","text"),
        ("amount","Amount (INR)","number"),("status","Status (Pending / Approved / Rejected)","text")
    ], allow_delete=role in ["CFO"])
    rows = list_rows("expenses")
    pending = [r for r in rows if r["status"].lower()=="pending"]
    if pending and role in ["CFO","Approving Manager"]:
        st.subheader("Expense approval")
        chosen = st.selectbox("Select expense ID", [r["id"] for r in pending])
        new_status = st.selectbox("Decision", ["Approved","Rejected"])
        if st.button("Submit decision"):
            update_status("expenses", chosen, new_status, user["id"])
            st.success("Decision recorded.")
            st.rerun()
elif page == "HR & People":
    require_role(role, ["HR Admin","Manager","Employee"])
    if role in ["HR Admin"]:
        table_page("employees", "Employee directory", [
            ("employee_name","Employee name","text"),("department","Department","text"),
            ("job_title","Job title","text"),("work_email","Work email","text")
        ], allow_delete=True)
    else:
        st.info("Your HR view is restricted. Employee self-service and manager-scoped records are planned for the next phase.")
        st.write("Contact HR to update your profile or submit a leave request.")
elif page == "Employee Workspace":
    st.subheader("Employee Workspace")
    table_page("tasks", "Team tasks", [
        ("task_name","Task name","text"),("assignee","Assigned employee","text"),
        ("priority","Priority","text"),("status","Status","text")
    ], allow_delete=False)
    st.write("Leave requests, time logs, reimbursements and announcements are planned extensions.")
elif page == "Clients & Sales":
    table_page("clients", "Client directory", [
        ("client_name","Client name","text"),("contact_email","Contact email","text"),
        ("phone","Phone","text"),("status","Relationship status","text")
    ], allow_delete=role in ["CEO","Department Head"])
elif page == "Performance":
    require_role(role, ["Chairman","Board of Directors","CEO","CFO","COO","Department Head","Manager","Employee","HR Admin"])
    st.subheader("Staff Performance & KPI")
    st.caption("Performance snapshots are cycle-based. Scores are coaching indicators, not automatic employment or compensation decisions.")
    cycle = st.selectbox("Review cycle", ["quarterly", "monthly", "annual"], index=0)
    can_record = role in ["HR Admin", "System Administrator", "Manager", "Department Head"]
    if can_record:
        with st.expander("＋ Record / update a performance snapshot"):
            conn=get_conn()
            if role in ["Manager", "Department Head"]:
                people=conn.execute("""WITH RECURSIVE reports(id) AS (SELECT id FROM users WHERE manager_id=? UNION ALL SELECT u.id FROM users u JOIN reports r ON u.manager_id=r.id) SELECT id,full_name FROM users WHERE id IN (SELECT id FROM reports) AND active=1 ORDER BY full_name""",(user["id"],)).fetchall()
            else:
                people=conn.execute("SELECT id,full_name FROM users WHERE active=1 AND id<>? ORDER BY full_name",(user["id"],)).fetchall()
            conn.close()
            if not people:
                st.info("No eligible employee accounts are assigned to your reporting scope yet. Set manager_id in the users table first.")
            else:
                with st.form("performance_snapshot_form"):
                    person=st.selectbox("Employee", options=[r["id"] for r in people], format_func=lambda x: next(r["full_name"] for r in people if r["id"]==x))
                    a,b,c,d=st.columns(4)
                    task=a.slider("Task / SLA",0.0,1.0,0.90,0.01)
                    quality=b.slider("Quality",0.0,1.0,0.92,0.01)
                    okr=c.slider("OKR progress",0.0,1.0,0.85,0.01)
                    collab=d.slider("Collaboration",0.0,1.0,0.88,0.01)
                    bonus=st.number_input("Manager milestone bonus (0–5)",0.0,5.0,0.0,0.5)
                    reason=st.text_input("Bonus / calibration reason (required if bonus is above zero)")
                    submitted=st.form_submit_button("Save performance snapshot",type="primary")
                if submitted:
                    if bonus>0 and not reason.strip(): st.error("Add a written reason for the bonus.")
                    else:
                        try:
                            score=save_performance_snapshot(person,cycle,{"task_score":task,"quality_score":quality,"okr_score":okr,"collab_score":collab,"bonus_points":bonus},user["id"])
                            log_event(user["id"],"PERFORMANCE_CALIBRATION",f"Saved snapshot for user {person}; reason: {reason}",resource_type="performance_snapshot",resource_id=f"{person}:{cycle}")
                            st.success(f"Snapshot saved. Final score: {score:.2f}/100")
                        except Exception as exc: st.error(f"Could not save snapshot: {exc}")
    conn=get_conn()
    scoped=get_scoped_leaderboard(conn,user,cycle)
    conn.close()
    st.subheader("Your authorized performance view")
    if not scoped:
        st.info("No performance snapshots are available for this cycle yet.")
    elif role in ["Chairman","Board of Directors"]:
        st.dataframe(scoped,use_container_width=True,hide_index=True)
        st.caption("Board view is aggregated by department; individual employee scores are not displayed.")
    else:
        st.dataframe(scoped,use_container_width=True,hide_index=True)
        st.caption("Rows are limited by your role and reporting scope. Managers see their direct and indirect reports; employees see only their own record.")
    st.info("Fairness controls still required for a production rollout: minimum active days, priority-weighted task scoring, approved scope changes, quality/rework validation, OKR sign-off, calibration, dispute window and anti-gaming review.")
elif page == "Administration":
    require_role(role, ["System Administrator"])
    st.subheader("System Administration")
    with st.expander("Create a user account"):
        with st.form("new_user"):
            full = st.text_input("Full name")
            uname = st.text_input("Username")
            email = st.text_input("Email")
            pwd = st.text_input("Temporary password (12+ characters)", type="password")
            newrole = st.selectbox("Role", ["Chairman","Board of Directors","Company Secretary","CEO","CFO","COO","Department Head","Manager","HR Admin","Finance Team","Approving Manager","Employee"])
            if st.form_submit_button("Create user"):
                if len(pwd)<12 or not all([full,uname,email]):
                    st.error("Complete all fields and use a password of at least 12 characters.")
                else:
                    try:
                        create_user(full,uname,email,pwd,newrole)
                        log_event(user["id"],"USER_CREATED",f"Created {uname} with role {newrole}")
                        st.success("User created.")
                    except Exception as e:
                        st.error(f"Could not create user: {e}")
    with st.expander("Organization structure: departments and reporting lines"):
        with st.form("create_department_form"):
            dept_name=st.text_input("New department name")
            dept_submit=st.form_submit_button("Add department")
        if dept_submit:
            if not dept_name.strip(): st.error("Enter a department name.")
            else:
                conn=get_conn()
                try:
                    conn.execute("INSERT INTO departments(name) VALUES(?)",(dept_name.strip(),)); conn.commit()
                    log_event(user["id"],"DEPARTMENT_CREATED",f"Created department {dept_name}",resource_type="department",resource_id=dept_name.strip())
                    st.success("Department added.")
                except Exception as exc: st.error(f"Could not add department: {exc}")
                finally: conn.close()
        conn=get_conn()
        people=conn.execute("SELECT id,full_name,role FROM users WHERE active=1 ORDER BY full_name").fetchall()
        departments=conn.execute("SELECT id,name FROM departments ORDER BY name").fetchall()
        conn.close()
        if people and departments:
            with st.form("assign_reporting_form"):
                person_id=st.selectbox("User",[r["id"] for r in people],format_func=lambda x: next(r["full_name"]+" — "+r["role"] for r in people if r["id"]==x))
                department_id=st.selectbox("Department",[r["id"] for r in departments],format_func=lambda x: next(r["name"] for r in departments if r["id"]==x))
                managers=[r for r in people if r["id"]!=person_id and r["role"] in ["Manager","Department Head","CEO","COO"]]
                manager_options=[None]+[r["id"] for r in managers]
                manager_id=st.selectbox("Reports to (optional)",manager_options,format_func=lambda x: "No manager" if x is None else next(r["full_name"] for r in managers if r["id"]==x))
                assign_submit=st.form_submit_button("Save organization assignment")
            if assign_submit:
                if manager_id==person_id: st.error("A user cannot report to themselves.")
                else:
                    conn=get_conn(); conn.execute("UPDATE users SET department_id=?,manager_id=? WHERE id=?",(department_id,manager_id,person_id)); conn.commit(); conn.close()
                    log_event(user["id"],"ORG_ASSIGNMENT_UPDATED",f"Updated department and manager for user {person_id}",resource_type="user",resource_id=person_id)
                    st.success("Organization assignment saved.")
        else:
            st.caption("Create departments and user accounts before assigning reporting lines.")

    st.subheader("Security audit log (append-only in application)")
    st.dataframe(list_rows("audit_logs"), use_container_width=True, hide_index=True)
    st.caption("Audit rows are protected against ordinary UPDATE/DELETE statements. A database owner can still alter a local SQLite file; use external write-restricted logging for tamper-resistant production audit trails.")
    st.subheader("Database backup and recovery")
    if POSTGRES_BACKEND:
        st.info("This app uses Supabase PostgreSQL. Manage backups and point-in-time recovery from your Supabase project dashboard.")
    else:
        st.warning("Restoring a backup replaces the current database. Download a safety copy first.")
        if st.button("Create database backup"):
            path = backup_database()
            st.success(f"Backup created: {path}")
            with open(path,"rb") as f:
                st.download_button("Download backup", f, file_name=os.path.basename(path), mime="application/octet-stream")
        uploaded = st.file_uploader("Choose a SHADOW database backup", type=["db"])
        confirm = st.checkbox("I understand that restoring replaces current database data.")
        if st.button("Restore selected backup", disabled=not (uploaded and confirm)):
            tmp = "restore_upload.db"
            with open(tmp,"wb") as f: f.write(uploaded.getbuffer())
            safety_copy = restore_database(tmp)
            log_event(user["id"],"DATABASE_RESTORED",f"Database restored from uploaded backup; pre-restore safety copy: {safety_copy}",resource_type="database",resource_id="restore")
            st.success(f"Database restored. A pre-restore safety copy was created: {safety_copy}. Please sign in again.")
            st.session_state.user = None
            st.rerun()

st.divider()
st.caption("SHADOW • Python + Streamlit • Starter release. Configure persistent PostgreSQL and external encrypted backups before production use.")
