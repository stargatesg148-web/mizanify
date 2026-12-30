# MIZANIFY — Implementation Evidence Report

Date: 2026-11-25
Backend: FastAPI + SQLAlchemy + SQLite (port 8000)
Frontend: React + TypeScript + Vite + Tailwind (port 5174)

## 1. Database Health Check — RESOLVED
- Symptom: `/api/v1/health` reported `database: disconnected`.
- Root cause: `db.execute("SELECT 1")` is invalid in SQLAlchemy 2.x (requires `text()`).
- Fix: `backend/app/api/v1/routes.py` now uses `db.execute(text("SELECT 1"))`.
- Result: `{"status":"ok","database":"connected","ai_enabled":true,"ai_available":false}`.

## 2. Alembic Migrations — DONE
- Added missing `alembic/script.py.mako` template.
- Generated and applied initial migration `c7a241df8a53` (baseline; tables already created via `create_all`).
- `alembic current` → `c7a241df8a53 (head)`.

## 3. Permission & Isolation Tests — PASSED
Script: `backend/test_permissions.py` (9 accounts across 2 orgs + platform admin).
Key results:
- Org1 caseworker CANNOT see Org2 services/requests (isolation correct).
- Org2 caseworker CANNOT see Org1 services (isolation correct).
- Beneficiary sees only own requests.
- Org admin sees only own org's users/services/requests/beneficiaries.
- Platform admin sees all organizations and users.
- Cross-org assign attempt blocked.
- Role gating enforced (403 for unauthorized roles).

## 4. End-to-End Journey — 17/17 PASSED
Script: `backend/test_e2e_journey.py`. Full lifecycle:
1. Beneficiary creates draft → 2. submits → 3. supervisor assigns to caseworker →
4. under_verification → 5. additional info requested → 6. beneficiary responds →
7. under_human_review → 8. supervisor closes → 9. beneficiary views history (6 events) →
10. notifications delivered (16).
Also fixed: assign endpoint now returns 400 (not 500) on invalid worker.

## 5. Security Verification — 10/10 PASSED
Script: `backend/test_security.py`.
- Passwords bcrypt-hashed (`$2b$12$`), never plaintext.
- Wrong password → 401; correct → 200.
- Invalid/missing token → 401.
- Refresh token rejected as access token (type validation).
- SQL-injection login attempt safely rejected (422).
- Account lockout after 5 failed attempts (correct password still 401 while locked).

## 6. Configuration & Hardening
- `SECRET_KEY` default dev value present — MUST be overridden in production.
- `DEBUG=true` in `.env` — set `false` in production (disables /docs).
- CORS restricted to localhost origins (allow_credentials=True).
- GEMINI_API_KEY empty → AI gracefully disabled (`ai_available=false`).
- Added `.gitignore` protecting `.env`, `*.db`, `__pycache__`, `node_modules`.
- Fixed `.env.example` CORS format (JSON array) to prevent startup parse crash.

## 7. Frontend Build — FAILS (known)
`npm run build` fails TypeScript strict checks. Root causes:
- API response typing: pages treat `AxiosResponse` as the payload (missing `.data`).
- Missing exports in `services/api.ts` (User, Service, AssistanceRequest, etc.).
- `verbatimModuleSyntax` requires `import type` for type-only imports.
- Unused imports/vars (TS6133) and duplicate identifiers.
This is a frontend type-layer refactor, independent of backend correctness.

## 8. SHA-256 Evidence (key files)
```
683331049A7A8B8A636DA63040AB4FB340F0E68F23AAC6468322A396D575DD62  backend/app/main.py
D8A0B012B934B48945A36C7AC1D08103BCF9F700BB4745DD55BA1DAF1BE61034  backend/app/core/security.py
E4624B69EE0DAC8C922DC8198519098DD9764AB480EA5A22F30F164468ED6DCF  backend/app/core/config.py
2CB9F6AD8F1337A1857E47B5B17CE848E3033D379F0657351B6C95E702983D3F  backend/app/core/dependencies.py
2056512AC0CE1B2F5260AE08AA2CCAEC01F68AD30F1CE1E6FAD1BF97992AF1FF  backend/app/api/v1/routes.py
CBD57429D9DF1FAC201E0CF26AE9A68F3BA60D030E835BE19C63F0A1B503775A  backend/app/models/__init__.py
FF790D5A2A94AF4A644802F9B0DB6AE0F5F7D837E3281DF284CB650A6F5F3531  backend/app/services/auth_service.py
24AA55D43AEE8056466940DF93296453F73906BB5A24DA0C99EC530F50D7FBC3  backend/app/services/request_service.py
D94F274D4278ABD987F7B3B064DED713BFE0F034840B2CDCA140C516B8D268D5  backend/app/services/ai_service.py
C458B8BDF52863AA5CFBA82E3A2CA5BF504DFD5013AE5D9319A3D80D49B00EE3  backend/app/schemas/__init__.py
D251F5456E879570B85B3D4F12FFA7C665CB8DF14A27C9E0F3F60CE664852CA1  backend/alembic/versions/c7a241df8a53_initial_migration.py
5E0581B8E257E624A10D363EA72C82A74D5A2D71F08D54A4F50DE9B20FBA4F3E  backend/create_test_data.py
C56DB610452CF918BF911E80936AC52E9F4486042B5CEF627C88703F7DD6DF4E  backend/test_permissions.py
432A4D17F5A2565F9AEF57B850DA678414F742FE7BBA3CEC597AB639CB997694  backend/test_e2e_journey.py
3057C9C29E926F982E5C64FFE3CEB3DBA1CA929CA96CD051C4C65832494418EF  backend/test_security.py
5282090201775564EFB3AB7527F077D42EF14E60F043D6EDDD89229115E7F480  .gitignore
```

## Test Accounts (synthetic)
- Platform Admin: sysadmin@msa.gov.sa / SysAdmin123!
- Org1 Admin: admin1@msa.gov.sa / Admin123!
- Org1 Case Worker: caseworker1@msa.gov.sa / Worker123!
- Org1 Supervisor: reviewer1@msa.gov.sa / Reviewer123!
- Org2 Admin: admin2@msa.gov.sa / Admin123!
- Org2 Case Worker: caseworker2@msa.gov.sa / Worker123!
- Beneficiaries: abdullah@ / aisha@ / saud@example.com / Beneficiary123!

## Summary
Backend: health fixed, migrations added, RBAC + org isolation verified, full request lifecycle E2E green, security controls verified (10/10). Artifacts backed up to `artifacts/tests/`. Remaining: frontend TypeScript type-layer refactor; production hardening (override SECRET_KEY, DEBUG=false).