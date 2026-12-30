"""POP-005 regression: timezone-aware datetimes from the web frontend
(JavaScript Date.toISOString() always emits 'Z') must not crash movement /
distribution recording with naive-vs-aware comparison TypeErrors (HTTP 500).
Runs on tests/conftest.py isolated DB."""
def _auth(token):
    return {"Authorization": f"Bearer {token}"}

T0 = "2026-01-01T12:00:00"


def _setup(client, seed):
    tok = seed["tokens"]["admin1"]
    r = client.post("/api/v1/locations", headers=_auth(tok), json={
        "location_type": "camp", "name": "Camp", "code": "CAMP"})
    assert r.status_code == 201, r.text
    camp = r.json()["id"]
    r = client.post("/api/v1/locations", headers=_auth(tok), json={
        "location_type": "camp", "name": "Camp 2", "code": "CAMP2"})
    assert r.status_code == 201, r.text
    camp2 = r.json()["id"]
    r = client.post("/api/v1/households", headers=_auth(tok), json={
        "initial_location_id": camp, "effective_at": T0, "head_user_id": None})
    assert r.status_code == 201, r.text
    return tok, camp, camp2, r.json()["id"]


def test_movement_with_timezone_aware_effective_at(client, seed):
    _, camp, camp2, hhid = _setup(client, seed)
    cw = seed["tokens"]["cw1"]
    # JS-style aware timestamp (also with trailing Z)
    r = client.post(f"/api/v1/households/{hhid}/movements", headers=_auth(cw), json={
        "location_id": camp2, "effective_at": "2026-01-05T00:00:00+00:00"})
    assert r.status_code == 201, r.text
    r2 = client.get(f"/api/v1/households/{hhid}/movements", headers=_auth(cw))
    assert r2.status_code == 200 and len(r2.json()) >= 2


def test_distribution_with_timezone_aware_distributed_at(client, seed):
    tok, camp, camp2, hhid = _setup(client, seed)
    r = client.post("/api/v1/distribution-campaigns", headers=_auth(tok), json={
        "name": "Camp", "code": "C1", "location_id": camp})
    assert r.status_code == 201, r.text
    camp_id = r.json()["id"]
    r = client.post(f"/api/v1/distribution-campaigns/{camp_id}/items", headers=_auth(tok), json={
        "item_name": "Kit", "unit": "kit"})
    assert r.status_code == 201, r.text
    item_id = r.json()["id"]
    r = client.post(f"/api/v1/distribution-campaigns/{camp_id}/activate", headers=_auth(tok))
    assert r.status_code == 200, r.text
    r = client.post("/api/v1/distributions", headers=_auth(seed["tokens"]["cw1"]), json={
        "campaign_id": camp_id, "item_id": item_id, "household_id": hhid,
        "location_id": camp, "quantity": 1,
        "distributed_at": "2026-01-06T00:00:00Z", "idempotency_key": "pop005-aware-1"})
    assert r.status_code == 201, r.text
    assert r.json()["distribution"]["status"] == "recorded"
