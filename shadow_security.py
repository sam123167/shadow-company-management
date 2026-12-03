import streamlit as st
import bcrypt

ROLE_PAGES = {
    "Overview": ["Chairman","Board of Directors","Company Secretary","CEO","CFO","COO","Department Head","Manager","HR Admin","Finance Team","Approving Manager","Employee","System Administrator"],
    "Board Governance": ["Chairman","Board of Directors","Company Secretary"],
    "Executive Dashboard": ["Chairman","Board of Directors","CEO","CFO","COO"],
    "Operations": ["CEO","COO","Department Head","Manager"],
    "Finance": ["CFO","Finance Team","Approving Manager"],
    "HR & People": ["HR Admin","Manager","Employee"],
    "Employee Workspace": ["Manager","Employee"],
    "Clients & Sales": ["CEO","Department Head","Manager"],
    "Performance": ["Chairman","Board of Directors","CEO","CFO","COO","Department Head","Manager","Employee","HR Admin"],
    "Administration": ["System Administrator"],
}

def can_access(role, page):
    return role in ROLE_PAGES.get(page, [])

def require_role(role, allowed):
    if role not in allowed:
        st.error("403 — You are not authorized to access this section.")
        st.stop()

def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

if __name__ == "__main__":
    import runpy
    from pathlib import Path

    runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
