"""POP-003 API tests: persons, households, memberships, movements, splits,
distributions, tenant isolation. Runs on tests/conftest.py isolated DB."""
def _auth(token):
    return {"Authorization": f"Bearer {token}"}

T0 = "2026-01-01T12:00:00"


def _locs(client, token):
    def mk(parent, typ, name, code):
        body = {"location_type": typ, "name": name, "code": code}
        if parent:
            body["parent_id"] = parent
        r = client.post("/api/v1/locations", headers=_auth(token), json=body)
        assert r.status_code == 201, r.text
        return r.json()["id"]
    country = mk(None, "country", "Country", "CTY")
    gov = mk(country, "governorate", "Gov", "GOV")
    camp_a = mk(gov, "camp", "Camp A", "CAMPA")
    camp_b = mk(gov, "camp", "Camp B", "CAMPB")
    return country, gov, camp_a, camp_b


def _household(client, token, camp_id, head=None, members=None, buckets=None, eff=T0):
    payload = {"initial_location_id": camp_id, "effective_at": eff,
               "head_user_id": head, "initial_members": members or [],
               "demographic_counts": buckets or []}
    r = client.post("/api/v1/households", headers=_auth(token), json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def test_register_person_without_login_account(client, seed):
    tok = seed["tokens"]["admin1"]
    r = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "No Login Person", "gender": "female",
        "date_of_birth": "2020-01-01T00:00:00", "national_id": "NID-1"})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["user_id"] is None and p["organization_id"] == seed["org1"]
    assert p["household_id"] is None and p["member_status"] == "active"
    # Duplicate national_id in same org -> 409
    r2 = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "Different Name", "national_id": "NID-1"})
    assert r2.status_code == 409, r2.text
    # Same name, different DOB: names alone are not identity -> allowed
    r3 = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "No Login Person", "gender": "female",
        "date_of_birth": "2019-01-01T00:00:00"})
    assert r3.status_code == 201, r3.text
    # Same normalized name + exact DOB + gender, no national_id -> duplicate
    r4 = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "no login  person", "gender": "female",
        "date_of_birth": "2020-01-01T00:00:00"})
    assert r4.status_code == 409, r4.text


def test_register_person_linked_to_existing_account(client, seed):
    tok = seed["tokens"]["admin1"]
    r = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "Linked Person", "linked_user_id": seed["ben2"],
        "date_of_birth": "1995-05-05T00:00:00", "gender": "male"})
    assert r.status_code == 201, r.text
    assert r.json()["user_id"] == seed["ben2"]
    # Same account cannot be linked to a second person
    r2 = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "Other Person", "linked_user_id": seed["ben2"]})
    assert r2.status_code == 409, r2.text
    # Cross-org linked account (ben3 is in org2) -> 403
    r3 = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "Cross Org", "linked_user_id": seed["ben3"]})
    assert r3.status_code == 403, r3.text
    # The linked beneficiary can read their own person record; another cannot
    assert client.get(f"/api/v1/persons/{r.json()['id']}", headers=_auth(seed["tokens"]["ben2"])).status_code == 200
    assert client.get(f"/api/v1/persons/{r.json()['id']}", headers=_auth(seed["tokens"]["ben1"])).status_code == 403


def test_household_without_head_and_multiple_named_persons(client, seed):
    tok = seed["tokens"]["admin1"]
    _, _, camp_a, _ = _locs(client, tok)
    hh = _household(client, tok, camp_a, head=None,
                    buckets=[{"age_group": "0-4", "sex": "female", "count": 2}])
    assert hh["primary_beneficiary_id"] is None
    bd = client.get(f"/api/v1/households/{hh['id']}/breakdown?as_of=2026-01-02T12:00:00", headers=_auth(tok))
    assert bd.status_code == 200, bd.text
    assert bd.json()["total"] == 2 and bd.json()["named_total"] == 0
    # Staff list is org-scoped and finds it
    lst = client.get("/api/v1/households", headers=_auth(tok))
    assert lst.status_code == 200 and any(h["id"] == hh["id"] for h in lst.json())
    # Multiple named persons added to a headed household
    hh2 = _household(client, tok, camp_a, head=seed["ben1"], members=[
        {"full_name": "Kid One", "family_relationship": "child", "date_of_birth": "2018-01-01T00:00:00"},
        {"full_name": "Kid Two", "family_relationship": "child"},
    ])
    assert len(hh2["members"]) == 2
    assert all(m["user_id"] is None for m in hh2["members"])  # independent persons
    bd2 = client.get(f"/api/v1/households/{hh2['id']}/breakdown?as_of=2026-01-02T12:00:00", headers=_auth(tok)).json()
    assert bd2["named_head"] == 1 and bd2["named_members"] == 2 and bd2["total"] == 3
    # Seed head ben1 has no DOB in the fixture, so unknown = head + Kid Two.
    assert bd2["age_groups"]["unknown"]["named"] == 2


def test_membership_add_transfer_and_history(client, seed):
    tok = seed["tokens"]["admin1"]
    _, _, camp_a, camp_b = _locs(client, tok)
    hh1 = _household(client, tok, camp_a, head=seed["ben1"])
    hh2 = _household(client, tok, camp_b, head=seed["ben2"])
    p = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "Mover", "gender": "female", "date_of_birth": "2001-01-01T00:00:00"})
    assert p.status_code == 201, p.text
    pid = p.json()["id"]
    add = client.post("/api/v1/memberships", headers=_auth(tok), json={
        "person_id": pid, "household_id": hh1["id"], "effective_at": "2026-01-05T12:00:00",
        "family_relationship": "child"})
    assert add.status_code == 201, add.text
    # Second open membership without transfer -> 409
    dup = client.post("/api/v1/memberships", headers=_auth(tok), json={
        "person_id": pid, "household_id": hh2["id"], "effective_at": "2026-01-06T12:00:00"})
    assert dup.status_code == 409, dup.text
    tr = client.post("/api/v1/memberships/transfer", headers=_auth(seed["tokens"]["sup1"]), json={
        "person_id": pid, "to_household_id": hh2["id"], "effective_at": "2026-01-10T12:00:00"})
    assert tr.status_code == 200, tr.text
    hist = client.get(f"/api/v1/persons/{pid}/memberships", headers=_auth(tok))
    assert hist.status_code == 200, hist.text
    rows = hist.json()
    assert len(rows) == 2
    assert rows[0]["household_id"] == hh1["id"] and rows[0]["effective_to"] is not None
    assert rows[1]["household_id"] == hh2["id"] and rows[1]["effective_to"] is None
    b1 = client.get(f"/api/v1/households/{hh1['id']}/breakdown?as_of=2026-01-07T12:00:00", headers=_auth(tok)).json()
    b2 = client.get(f"/api/v1/households/{hh2['id']}/breakdown?as_of=2026-01-07T12:00:00", headers=_auth(tok)).json()
    assert b1["named_members"] == 1 and b2["named_members"] == 0  # historical truth


def test_person_update_unknown_and_deactivate_closes_membership(client, seed):
    tok = seed["tokens"]["admin1"]
    _, _, camp_a, _ = _locs(client, tok)
    hh = _household(client, tok, camp_a, head=seed["ben1"])
    p = client.post("/api/v1/persons", headers=_auth(tok), json={
        "full_name": "Editable", "household_id": hh["id"], "family_relationship": "child",
        "date_of_birth": "2015-01-01T00:00:00", "gender": "female", "effective_at": T0})
    assert p.status_code == 201, p.text
    pid = p.json()["id"]
    upd = client.put(f"/api/v1/persons/{pid}", headers=_auth(tok), json={
        "date_of_birth": None, "gender": "unknown", "full_name": "Editable Renamed"})
    assert upd.status_code == 200, upd.text
    assert upd.json()["date_of_birth"] is None and upd.json()["gender"] == "unknown"
    dec = client.post(f"/api/v1/persons/{pid}/deactivate", headers=_auth(tok))
    assert dec.status_code == 200, dec.text
    assert dec.json()["member_status"] == "inactive" and dec.json()["household_id"] is None
    hist = client.get(f"/api/v1/persons/{pid}/memberships", headers=_auth(tok)).json()
    assert hist and hist[-1]["effective_to"] is not None


def test_movement_history_api(client, seed):
    admin, cw = seed["tokens"]["admin1"], seed["tokens"]["cw1"]
    _, _, camp_a, camp_b = _locs(client, admin)
    hh = _household(client, admin, camp_a, head=seed["ben1"])
    r = client.post(f"/api/v1/households/{hh['id']}/movements", headers=_auth(cw), json={
        "location_id": camp_b, "effective_at": "2026-01-10T12:00:00", "reason": "relocation"})
    assert r.status_code == 201, r.text
    hist = client.get(f"/api/v1/households/{hh['id']}/movements", headers=_auth(seed["tokens"]["ben1"]))
    assert hist.status_code == 200 and len(hist.json()) == 2  # own head can read
    assert client.get(f"/api/v1/households/{hh['id']}/movements", headers=_auth(seed["tokens"]["ben2"])).status_code == 403
    assert client.get(f"/api/v1/households/{hh['id']}/movements", headers=_auth(seed["tokens"]["cw2"])).status_code == 403
    overlap = client.post(f"/api/v1/households/{hh['id']}/movements", headers=_auth(cw), json={
        "location_id": camp_a, "effective_at": "2026-01-05T12:00:00"})
    assert overlap.status_code == 400, overlap.text
    # Beneficiary cannot record a movement for their own household via POP API
    ben_move = client.post(f"/api/v1/households/{hh['id']}/movements", headers=_auth(seed["tokens"]["ben1"]), json={
        "location_id": camp_a, "effective_at": "2026-02-01T12:00:00"})
    assert ben_move.status_code == 403, ben_move.text


def test_split_request_approve_reject_api(client, seed):
    admin, cw, sup = seed["tokens"]["admin1"], seed["tokens"]["cw1"], seed["tokens"]["sup1"]
    _, _, camp_a, camp_b = _locs(client, admin)
    hh = _household(client, admin, camp_a, head=seed["ben1"], members=[
        {"full_name": "Stay", "family_relationship": "spouse"},
        {"full_name": "Leave", "family_relationship": "child"}],
        buckets=[{"age_group": "25-59", "sex": "female", "count": 4}])
    leave_id = [m for m in hh["members"] if m["full_name"] == "Leave"][0]["id"]
    req = client.post(f"/api/v1/households/{hh['id']}/split-requests", headers=_auth(cw), json={
        "effective_at": "2026-01-20T12:00:00", "member_ids": [leave_id],
        "aggregate_allocations": [{"age_group": "25-59", "sex": "female", "count": 1}],
        "destination_location_id": camp_b, "reason": "split"})
    assert req.status_code == 201, req.text
    rid = req.json()["id"]
    assert client.post(f"/api/v1/split-requests/{rid}/approve", headers=_auth(cw)).status_code == 403
    appr = client.post(f"/api/v1/split-requests/{rid}/approve", headers=_auth(sup))
    assert appr.status_code == 200, appr.text
    child = appr.json()
    assert child["id"] != hh["id"]
    cbd = client.get(f"/api/v1/households/{child['id']}/breakdown?as_of=2026-01-25T12:00:00", headers=_auth(admin)).json()
    assert cbd["total"] == 2 and cbd["location_id"] == camp_b
    # Rejection path on a second request changes nothing
    req2 = client.post(f"/api/v1/households/{hh['id']}/split-requests", headers=_auth(cw), json={
        "effective_at": "2026-02-01T12:00:00", "member_ids": [leave_id]})
    # member already moved -> request validation must fail
    assert req2.status_code == 400, req2.text


def test_distribution_record_replay_duplicate_and_void_api(client, seed):
    admin, cw, sup = seed["tokens"]["admin1"], seed["tokens"]["cw1"], seed["tokens"]["sup1"]
    _, _, camp_a, _ = _locs(client, admin)
    hh = _household(client, admin, camp_a, head=seed["ben1"])
    camp = client.post("/api/v1/distribution-campaigns", headers=_auth(admin), json={
        "name": "Food", "code": "FOOD", "location_id": camp_a,
        "starts_at": T0, "ends_at": "2026-01-31T12:00:00"})
    assert camp.status_code == 201, camp.text
    cid = camp.json()["id"]
    assert client.post(f"/api/v1/distribution-campaigns/{cid}/activate", headers=_auth(admin)).status_code == 200
    item = client.post(f"/api/v1/distribution-campaigns/{cid}/items", headers=_auth(admin), json={
        "item_name": "Parcel", "unit": "household", "planned_quantity": 10})
    assert item.status_code == 201, item.text
    iid = item.json()["id"]
    body = {"campaign_id": cid, "item_id": iid, "household_id": hh["id"], "location_id": camp_a,
            "quantity": 1, "distributed_at": "2026-01-03T12:00:00",
            "idempotency_key": "dk1", "receipt_reference": "DR1"}
    r1 = client.post("/api/v1/distributions", headers=_auth(cw), json=body)
    assert r1.status_code == 201, r1.text
    did = r1.json()["distribution"]["id"]
    assert r1.json()["distribution"]["location_name_snapshot"] == "Camp A"
    replay = client.post("/api/v1/distributions", headers=_auth(cw), json=body)
    assert replay.json()["replayed"] is True and replay.json()["distribution"]["id"] == did
    dup_receipt = client.post("/api/v1/distributions", headers=_auth(cw), json={**body, "idempotency_key": "dk2"})
    assert dup_receipt.status_code == 409, dup_receipt.text
    round2 = client.post("/api/v1/distributions", headers=_auth(cw), json={
        **body, "idempotency_key": "dk3", "receipt_reference": "DR2", "distributed_at": "2026-01-20T12:00:00"})
    assert round2.status_code == 201 and round2.json()["warnings"], round2.text
    # Void authorization: case worker cannot, supervisor can
    assert client.post(f"/api/v1/distributions/{did}/void", headers=_auth(cw),
                       json={"void_reason": "x"}).status_code == 403
    voided = client.post(f"/api/v1/distributions/{did}/void", headers=_auth(sup), json={"void_reason": "error"})
    assert voided.status_code == 200 and voided.json()["status"] == "voided"
    cov = client.get(f"/api/v1/reports/distributions/coverage?campaign_id={cid}", headers=_auth(admin))
    assert cov.status_code == 200 and cov.json()["received_count"] == 1  # round2 still recorded


def test_cross_tenant_and_platform_scope_api(client, seed):
    admin = seed["tokens"]["admin1"]
    _, _, camp_a, _ = _locs(client, admin)
    hh = _household(client, admin, camp_a, head=seed["ben1"])
    assert client.get(f"/api/v1/households/{hh['id']}/breakdown", headers=_auth(seed["tokens"]["cw2"])).status_code == 403
    assert client.get(f"/api/v1/persons", headers=_auth(seed["tokens"]["cw2"])).status_code == 200  # own org only below
    persons2 = client.get("/api/v1/persons", headers=_auth(seed["tokens"]["cw2"])).json()
    assert all(p["organization_id"] == seed["org2"] for p in persons2)
    # org_admin1 explicitly naming org2 -> 403
    r = client.post("/api/v1/persons", headers=_auth(admin), json={
        "full_name": "Wrong Org", "organization_id": seed["org2"]})
    assert r.status_code == 403, r.text
    # Platform admin: no implicit scope (400), explicit scope works and is scoped
    plat = seed["tokens"]["platform"]
    assert client.get("/api/v1/locations", headers=_auth(plat)).status_code == 400
    scoped = client.get(f"/api/v1/locations?organization_id={seed['org1']}", headers=_auth(plat))
    assert scoped.status_code == 200, scoped.text
    assert all(loc["organization_id"] == seed["org1"] for loc in scoped.json())


def test_role_based_access_denial_api(client, seed):
    admin = seed["tokens"]["admin1"]
    _, _, camp_a, _ = _locs(client, admin)
    hh = _household(client, admin, camp_a, head=seed["ben1"])
    assert client.get("/api/v1/persons").status_code == 401
    assert client.post("/api/v1/locations", headers=_auth(seed["tokens"]["ben1"]), json={
        "location_type": "camp", "name": "X", "code": "BX"}).status_code == 403
    assert client.post("/api/v1/persons", headers=_auth(seed["tokens"]["cw1"]), json={
        "full_name": "CW Person"}).status_code == 403  # POP-002: org_admin registers persons
    assert client.post("/api/v1/distribution-campaigns", headers=_auth(seed["tokens"]["cw1"]), json={
        "name": "X", "code": "CX"}).status_code == 403
    assert client.post("/api/v1/distributions", headers=_auth(seed["tokens"]["ben1"]), json={
        "campaign_id": 1, "item_id": 1, "household_id": hh["id"], "location_id": camp_a,
        "quantity": 1, "distributed_at": T0, "idempotency_key": "x"}).status_code == 403
    # Beneficiary cannot read another beneficiary's household breakdown
    assert client.get(f"/api/v1/households/{hh['id']}/breakdown",
                      headers=_auth(seed["tokens"]["ben2"])).status_code == 403
    # Reports are staff-only and org-scoped
    rep = client.get("/api/v1/reports/population/by-location", headers=_auth(admin))
    assert rep.status_code == 200 and all(
        row["location_id"] == camp_a for row in rep.json())
    hist = client.get("/api/v1/reports/population/historical?as_of=2026-01-02T12:00:00", headers=_auth(admin))
    assert hist.status_code == 200, hist.text
