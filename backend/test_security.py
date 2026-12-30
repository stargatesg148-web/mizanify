#!/usr/bin/env python
"""Security verification tests"""

import requests
from app.db.session import SessionLocal
from app.models import User

import os
BASE = os.environ.get("TEST_BASE_URL", "http://localhost:8000/api/v1")
results = []


def check(name, cond, detail=""):
    results.append((name, cond))
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def run():
    print("=" * 60)
    print("SECURITY VERIFICATION")
    print("=" * 60)

    # 1. Passwords are hashed in DB (not plaintext)
    print("\n--- Password hashing ---")
    db = SessionLocal()
    user = db.query(User).filter(User.email == "admin1@msa.gov.sa").first()
    db.close()
    check("password is hashed (bcrypt)", user.hashed_password.startswith("$2b$"),
          f"prefix={user.hashed_password[:7]}")
    check("password not stored plaintext", "Admin123!" not in user.hashed_password)

    # 2. Wrong password rejected
    print("\n--- Wrong password rejection ---")
    r = requests.post(f"{BASE}/auth/login", json={"email": "admin1@msa.gov.sa", "password": "WrongPass!"})
    check("wrong password returns 401", r.status_code == 401, f"status={r.status_code}")

    # 3. Correct password accepted
    print("\n--- Correct password acceptance ---")
    r = requests.post(f"{BASE}/auth/login", json={"email": "admin1@msa.gov.sa", "password": "Admin123!"})
    check("correct password returns 200", r.status_code == 200, f"status={r.status_code}")
    check("token returned", "access_token" in r.json() if r.status_code == 200 else False)

    # 4. Invalid token rejected
    print("\n--- Invalid token rejection ---")
    r = requests.get(f"{BASE}/auth/me", headers={"Authorization": "Bearer invalid.token.here"})
    check("invalid token returns 401", r.status_code == 401, f"status={r.status_code}")

    # 5. Missing token rejected
    print("\n--- Missing token rejection ---")
    r = requests.get(f"{BASE}/auth/me")
    check("missing token returns 401", r.status_code == 401, f"status={r.status_code}")

    # 6. Refresh token cannot be used as access token
    print("\n--- Refresh token type validation ---")
    r = requests.post(f"{BASE}/auth/login", json={"email": "admin1@msa.gov.sa", "password": "Admin123!"})
    refresh = r.json()["refresh_token"]
    r2 = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {refresh}"})
    check("refresh token rejected as access", r2.status_code == 401, f"status={r2.status_code}")

    # 7. SQL injection attempt on login fails safely
    print("\n--- SQL injection resistance ---")
    r = requests.post(f"{BASE}/auth/login", json={"email": "admin' OR '1'='1", "password": "x"})
    check("SQL injection login fails", r.status_code in (401, 422), f"status={r.status_code}")

    # 8. Account lockout after 5 failed attempts
    print("\n--- Account lockout ---")
    lock_target = "caseworker2@msa.gov.sa"
    statuses = []
    for i in range(6):
        r = requests.post(f"{BASE}/auth/login", json={"email": lock_target, "password": "BadPass!"})
        statuses.append(r.status_code)
    # After 5 failures, account locks; 6th attempt (even with correct pw) should fail
    r = requests.post(f"{BASE}/auth/login", json={"email": lock_target, "password": "Worker123!"})
    check("account locked after 5 failures", r.status_code == 401,
          f"failed_statuses={statuses}, correct_pw_after_lock={r.status_code}")

    # Summary
    print("\n" + "=" * 60)
    passed = sum(1 for _, c in results if c)
    total = len(results)
    print(f"SECURITY RESULT: {passed}/{total} checks passed")
    print("=" * 60)


if __name__ == "__main__":
    run()