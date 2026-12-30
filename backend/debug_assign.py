import requests

BASE = "http://localhost:8000/api/v1"

r = requests.post(f"{BASE}/auth/login", json={"email": "reviewer1@msa.gov.sa", "password": "Reviewer123!"})
sh = {"Authorization": f"Bearer {r.json()['access_token']}"}

r2 = requests.post(f"{BASE}/auth/login", json={"email": "abdullah@example.com", "password": "Beneficiary123!"})
bh = {"Authorization": f"Bearer {r2.json()['access_token']}"}

r3 = requests.post(f"{BASE}/requests", headers=bh, json={"service_id": 1, "need_description": "test assign"})
rid = r3.json()["id"]
r4 = requests.post(f"{BASE}/requests/{rid}/submit", headers=bh)
print("submit:", r4.status_code)

r5 = requests.put(f"{BASE}/requests/{rid}/assign", headers=sh, json={"assigned_worker_id": 3})
print("assign:", r5.status_code, r5.text[:400])