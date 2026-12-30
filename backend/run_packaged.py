"""LAN-005 packaged entry point (PyInstaller). Subcommands:
  serve   (default) run the app (single worker; env-driven host/port/TLS)
  seed                  create the fresh LAN demo DB + synthetic accounts
  backup|verify|restore delegate to lan_demo_tools (isolated LAN DB only)
Environment is resolved BEFORE importing the application. No secrets printed.
"""
import os
import secrets as _secrets
import sys
import tempfile


def data_dir():
    return os.environ.get("MIZANIFY_LAN_DATA") or os.path.join(
        os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "MIZANIFY", "LANData")


def db_path():
    return os.path.join(data_dir(), "mizanify_lan_demo.db")


def ensure_secret(dd):
    path = os.path.join(dd, "secret.txt")
    if os.path.exists(path):
        with open(path, encoding="ascii") as f:
            val = f.read().strip()
        if len(val) >= 32:
            return val
    val = _secrets.token_hex(32)
    with open(path, "w", encoding="ascii") as f:
        f.write(val)
    print(f"Generated persistent SECRET_KEY at {path} (value not shown).")
    return val


def bootstrap_env():
    dd = data_dir()
    for sub in (dd, os.path.join(dd, "logs"), os.path.join(dd, "backups")):
        os.makedirs(sub, exist_ok=True)
    expected = db_path()
    preset = os.environ.get("DATABASE_URL", "")
    if preset:
        # Fail closed: a preset DATABASE_URL must resolve to the LAN demo DB.
        p = preset
        if p.startswith("sqlite:///"):
            p = p[len("sqlite:///"):]
        elif p.startswith("sqlite://"):
            p = p[len("sqlite://"):]
        else:
            print("REFUSED: DATABASE_URL preset is not a sqlite file URL.", file=sys.stderr)
            sys.exit(2)
        resolved = os.path.normpath(p.replace("/", "\\"))
        if os.path.normcase(resolved) != os.path.normcase(os.path.normpath(expected)):
            print(f"REFUSED: DATABASE_URL resolves to '{resolved}' but the approved "
                  f"LAN demo DB is '{expected}'.", file=sys.stderr)
            sys.exit(2)
    os.environ["DATABASE_URL"] = "sqlite:///" + expected.replace("\\", "/")
    os.environ["SECRET_KEY"] = ensure_secret(dd)
    os.environ.setdefault("LOG_DIR", os.path.join(dd, "logs"))
    os.environ["AI_ENABLED"] = "false"
    os.environ["DEBUG"] = "false"
    os.environ["ENVIRONMENT"] = "production"
    return dd


def cmd_seed():
    dd = bootstrap_env()
    from app.db.session import Base, engine, SessionLocal
    from app.core.security import get_password_hash
    from app.models import (Organization, User, UserRole, ServiceCategory,
                            Service, Household, FamilyMember)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Organization).filter(Organization.code == "DEMOORG").first():
            print("SEED_EXISTS demo DB already seeded; nothing changed.")
            return 0
        categories = [
            ("المساعدة الغذائية", "Food assistance"), ("المساعدة النقدية", "Cash assistance"),
            ("المأوى والإسكان", "Shelter and housing"), ("الدعم الصحي", "Health support"),
            ("التعليم", "Education"), ("الحماية", "Protection"),
            ("الدعم المتعلق بالإعاقة", "Disability-related support"),
            ("الخدمات الاجتماعية", "Social services"), ("المساعدة الطارئة", "Emergency assistance"),
            ("أخرى", "Other"),
        ]
        for name, name_en in categories:
            db.add(ServiceCategory(name=name, name_en=name_en, is_active=True))
        org = Organization(name="Demo Organization (Synthetic)", code="DEMOORG", is_active=True)
        db.add(org)
        db.commit()
        db.refresh(org)
        accounts = [
            ("demo.beneficiary@example.com", "Demo Beneficiary (Synthetic)", UserRole.BENEFICIARY, "LanBen#2026"),
            ("demo.caseworker@example.com", "Demo Caseworker (Synthetic)", UserRole.CASE_WORKER, "LanCW#2026"),
            ("demo.supervisor@example.com", "Demo Supervisor (Synthetic)", UserRole.SUPERVISOR, "LanSup#2026"),
            ("demo.admin@example.com", "Demo Org Admin (Synthetic)", UserRole.ORG_ADMIN, "LanAdm#2026"),
        ]
        users = {}
        for email, full_name, role, password in accounts:
            u = User(email=email, full_name=full_name, full_name_en=full_name, role=role,
                     organization_id=org.id, is_active=True, is_verified=True,
                     hashed_password=get_password_hash(password))
            db.add(u)
            db.commit()
            db.refresh(u)
            users[email] = u
        svc = Service(organization_id=org.id, service_code="DEMO-FOOD-001",
                      name="Demo Food Assistance (Synthetic)",
                      name_en="Demo Food Assistance (Synthetic)",
                      description="Synthetic demo-only food assistance service.",
                      category="food", status="published", availability="available",
                      is_active=True, requires_approval=True,
                      created_by=users["demo.admin@example.com"].id)
        db.add(svc)
        db.commit()
        db.refresh(svc)
        ben = users["demo.beneficiary@example.com"]
        hh = Household(household_reference="DEMO-HH-001", primary_beneficiary_id=ben.id,
                       organization_id=org.id, city="Demo City", district="Demo District",
                       household_size=2, information_status="provided", record_status="active")
        db.add(hh)
        db.commit()
        db.refresh(hh)
        db.add(FamilyMember(user_id=None, organization_id=org.id, household_id=hh.id,
                            full_name="Demo Household Member (Synthetic)",
                            full_name_en="Demo Household Member (Synthetic)",
                            family_relationship="child", gender="unknown",
                            has_disability=False, is_dependent=True, member_status="active"))
        db.commit()
        cred_path = os.path.join(dd, "lan_credentials.txt")
        with open(cred_path, "w", encoding="utf-8") as f:
            f.write("MIZANIFY LAN DEMO LOCAL-ONLY CREDENTIALS (synthetic)\n")
            f.write(f"database={db_path()}\n")
            for email, _n, role, password in accounts:
                f.write(f"{role.value}\t{email}\t{password}\n")
            f.write(f"org_id={org.id}\nservice_id={svc.id}\nhousehold_id={hh.id}\n")
    finally:
        db.close()
    print(f"SEED_OK database={db_path()}")
    print("ACCOUNTS demo.beneficiary@example.com (beneficiary), demo.caseworker@example.com "
          "(case_worker), demo.supervisor@example.com (supervisor), demo.admin@example.com (org_admin)")
    print("Passwords are ONLY in <data-dir>\\lan_credentials.txt on this host (not printed).")
    return 0


def cmd_serve():
    dd = bootstrap_env()
    import uvicorn
    from app.main import app as fastapi_app
    host = os.environ.get("APP_HOST", "127.0.0.1")
    port = int(os.environ.get("APP_PORT", "8000"))
    cert = os.environ.get("SSL_CERT") or None
    key = os.environ.get("SSL_KEY") or None
    scheme = "https" if cert and key else "http"
    print(f"MIZANIFY LAN demo serving {scheme}://{host}:{port} (single worker, AI disabled)")
    print(f"Data dir: {dd}")
    uvicorn.run(fastapi_app, host=host, port=port, workers=1,
                ssl_certfile=cert, ssl_keyfile=key, log_level="info")
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    rest = sys.argv[2:]
    if cmd == "seed":
        return cmd_seed()
    if cmd == "serve":
        return cmd_serve()
    if cmd in ("backup", "verify", "restore"):
        bootstrap_env()
        import argparse
        from types import SimpleNamespace
        import lan_demo_tools
        dd = data_dir()
        if cmd == "backup":
            return lan_demo_tools.cmd_backup(SimpleNamespace(data_dir=dd))
        if cmd == "verify":
            ap = argparse.ArgumentParser()
            ap.add_argument("--file", required=True)
            a, _ = ap.parse_known_args(rest)
            return lan_demo_tools.cmd_verify(SimpleNamespace(file=a.file))
        ap = argparse.ArgumentParser()
        ap.add_argument("--from", dest="file", required=True)
        ap.add_argument("--expected-sha256", default="")
        ap.add_argument("--app-stopped", action="store_true")
        a, _ = ap.parse_known_args(rest)
        return lan_demo_tools.cmd_restore(SimpleNamespace(
            data_dir=dd, file=a.file, expected_sha256=a.expected_sha256,
            app_stopped=a.app_stopped))
    print(f"Unknown command: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
