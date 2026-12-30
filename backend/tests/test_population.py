"""POP-002 tests: population service layer on isolated synthetic DB.

Uses tests/conftest.py fixtures (temp SQLite DB created per test; the
production mizanify.db and shared manual_test.db are never touched).
"""
from datetime import datetime, timedelta

import pytest

from app.db.session import SessionLocal
from app.models import (
    User, Household, AidDistribution, HouseholdSplitEvent,
)
from app.services.population_service import PopulationService

T0 = datetime(2026, 1, 1, 12, 0, 0)
D = timedelta(days=1)


@pytest.fixture()
def popdb():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _user(db, email):
    return db.query(User).filter(User.email == email).first()


def _svc(db):
    return PopulationService(db)


def _actors(db):
    return {
        "ben1": _user(db, "ben1@example.com"),
        "ben2": _user(db, "ben2@example.com"),
        "cw1": _user(db, "cw1@example.com"),
        "cw2": _user(db, "cw2@example.com"),
        "sup1": _user(db, "sup1@example.com"),
        "admin1": _user(db, "admin1@example.com"),
        "admin2": _user(db, "admin2@example.com"),
        "platform": _user(db, "platform@example.com"),
    }


def _locations(svc, admin):
    country = svc.create_location(admin, location_type="country", name="Country", code="CTY")
    gov = svc.create_location(admin, parent_id=country.id, location_type="governorate", name="Gov", code="GOV")
    district = svc.create_location(admin, parent_id=gov.id, location_type="district", name="District", code="DST")
    camp_a = svc.create_location(admin, parent_id=district.id, location_type="camp", name="Camp A", code="CAMPA")
    camp_b = svc.create_location(admin, parent_id=district.id, location_type="camp", name="Camp B", code="CAMPB")
    return country, gov, district, camp_a, camp_b


def _mixed_household(svc, admin, a, camp, head_email="ben1@example.com"):
    head = _user(svc.db, head_email)
    return svc.create_household(
        admin, head_user_id=head.id, initial_location_id=camp.id, effective_at=T0,
        initial_members=[
            {"full_name": "Member Known", "family_relationship": "child",
             "date_of_birth": datetime(2020, 6, 1), "gender": "female"},
            {"full_name": "Member UnknownDob", "family_relationship": "spouse", "gender": "male"},
        ],
        demographic_counts=[{"age_group": "5-11", "sex": "female", "count": 3}],
    )


def test_household_without_registered_head_aggregate_only(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = svc.create_household(
        a["admin1"], head_user_id=None, initial_location_id=camp_a.id, effective_at=T0,
        demographic_counts=[{"age_group": "0-4", "sex": "female", "count": 2},
                            {"age_group": "unknown", "sex": "unknown", "count": 1}])
    assert hh.primary_beneficiary_id is None
    bd = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + D)
    assert bd["named_head"] == 0 and bd["named_members"] == 0
    assert bd["aggregate_total"] == 3 and bd["total"] == 3
    assert bd["location_id"] == camp_a.id


def test_named_household_head_counted_exactly_once(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    bd = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + D)
    # head(1) + 2 named members + 3 aggregate = 6; head must not also be
    # counted as a family member.
    assert bd["named_head"] == 1
    assert bd["named_members"] == 2
    assert bd["aggregate_total"] == 3
    assert bd["total"] == 6
    assert bd["age_groups"]["unknown"]["named"] >= 1  # member without DOB


def test_mixed_no_double_counting_and_aggregate_conversion(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    before = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + 5 * D)
    assert before["total"] == 6
    svc.register_member(
        a["admin1"], hh.id,
        {"full_name": "Converted Child", "family_relationship": "child",
         "date_of_birth": datetime(2019, 3, 3), "gender": "female"},
        effective_at=T0 + 5 * D,
        aggregate_bucket={"age_group": "5-11", "sex": "female"})
    after = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + 6 * D)
    assert after["named_members"] == 3
    assert after["aggregate_total"] == 2
    assert after["total"] == 6  # naming someone must not change the total


def test_unknown_age_handling(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    a["ben1"].date_of_birth = datetime(1990, 1, 1)
    popdb.commit()
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = svc.create_household(
        a["admin1"], head_user_id=a["ben1"].id, initial_location_id=camp_a.id, effective_at=T0,
        initial_members=[{"full_name": "No Dob", "family_relationship": "other"}],
        demographic_counts=[{"age_group": "unknown", "sex": "unknown", "count": 4}])
    bd = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + D)
    assert bd["age_groups"]["unknown"]["named"] == 1
    assert bd["age_groups"]["unknown"]["aggregate"] == 4
    assert bd["total"] == 1 + 1 + 4


def test_same_head_multiple_households_allowed(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    h1 = svc.create_household(a["admin1"], head_user_id=a["ben1"].id,
                              initial_location_id=camp_a.id, effective_at=T0)
    h2 = svc.create_household(a["admin1"], head_user_id=a["ben1"].id,
                              initial_location_id=camp_b.id, effective_at=T0)
    assert h1.id != h2.id
    assert svc.get_breakdown(a["admin1"], h1.id, as_of=T0 + D)["total"] == 1
    assert svc.get_breakdown(a["admin1"], h2.id, as_of=T0 + D)["total"] == 1


def test_location_hierarchy_and_invalid_parents(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    country, gov, district, camp_a, camp_b = _locations(svc, a["admin1"])
    # Extensible depth: locality under camp under district under governorate.
    area = svc.create_location(a["admin1"], parent_id=camp_a.id, location_type="area", name="Area 1", code="ARA1")
    settlement = svc.create_location(a["admin1"], parent_id=area.id, location_type="settlement", name="Sett 1", code="SET1")
    assert settlement.parent.parent.parent.id == district.id
    # Invalid: unknown type
    with pytest.raises(ValueError):
        svc.create_location(a["admin1"], location_type="planet", name="X", code="X1")
    # Invalid: parent in another org
    org2_district = svc.create_location(a["admin2"], location_type="district", name="Other District", code="ODS")
    with pytest.raises(PermissionError):
        svc.create_location(a["admin1"], parent_id=org2_district.id, location_type="camp", name="X", code="X2")
    # Invalid: self-parent and cycle via update
    with pytest.raises(ValueError):
        svc.update_location_parent(a["admin1"], camp_a.id, camp_a.id)
    with pytest.raises(ValueError):
        svc.update_location_parent(a["admin1"], country.id, camp_a.id)
    with pytest.raises(PermissionError):
        svc.update_location_parent(a["admin1"], camp_b.id, org2_district.id)
    # Invalid: inactive parent
    tmp = svc.create_location(a["admin1"], parent_id=district.id, location_type="area", name="Tmp", code="TMP")
    svc.deactivate_location(a["admin1"], tmp.id)
    with pytest.raises(ValueError):
        svc.create_location(a["admin1"], parent_id=tmp.id, location_type="camp", name="Y", code="Y1")
    assert tmp.is_active is False  # soft-deactivated, row preserved


def test_household_movement_history_preserved(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    ref = hh.household_reference
    moved = svc.record_movement(a["cw1"], hh.id, camp_b.id, T0 + 10 * D, reason="evacuation", source="field_report")
    assert moved.location_id == camp_b.id
    history = svc.movement_history(a["cw1"], hh.id)
    assert len(history) == 2
    assert history[0].location_id == camp_a.id and history[0].effective_to == T0 + 10 * D
    assert history[1].location_id == camp_b.id and history[1].effective_to is None
    fresh = svc.get_household(a["cw1"], hh.id)
    assert fresh.household_reference == ref  # identity preserved
    assert svc.location_at(a["cw1"], hh.id, T0 + 5 * D).location_id == camp_a.id
    assert svc.location_at(a["cw1"], hh.id, T0 + 15 * D).location_id == camp_b.id
    # Overlapping / backdated movement rejected, history untouched
    with pytest.raises(ValueError):
        svc.record_movement(a["cw1"], hh.id, camp_a.id, T0 + 5 * D)
    assert len(svc.movement_history(a["cw1"], hh.id)) == 2
    # Beneficiary cannot record movements through the service layer
    with pytest.raises(PermissionError):
        svc.record_movement(a["ben1"], hh.id, camp_a.id, T0 + 20 * D)


def _setup_campaign(svc, admin, camp):
    campaign = svc.create_campaign(admin, name="Food Round 1", code="FOOD1", location_id=camp.id,
                                   starts_at=T0, ends_at=T0 + 30 * D)
    svc.activate_campaign(admin, campaign.id)
    item = svc.create_item(admin, campaign.id, item_name="Food parcel", unit="household", planned_quantity=100)
    return campaign, item


def test_distribution_snapshot_history_and_replay(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    r1 = svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=2,
                                 distributed_at=T0 + 2 * D, idempotency_key="key-1", receipt_reference="R-1")
    assert r1["replayed"] is False
    assert r1["distribution"].location_name_snapshot == "Camp A"
    period_at_dist = svc.location_at(a["cw1"], hh.id, T0 + 2 * D)
    assert r1["distribution"].location_period_id == period_at_dist.id
    # Idempotent replay: same operation key returns the same row
    replay = svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=2,
                                     distributed_at=T0 + 2 * D, idempotency_key="key-1", receipt_reference="R-1")
    assert replay["replayed"] is True
    assert replay["distribution"].id == r1["distribution"].id
    assert popdb.query(AidDistribution).count() == 1
    # After a later move, the historical snapshot stays at Camp A
    svc.record_movement(a["cw1"], hh.id, camp_b.id, T0 + 10 * D, reason="relocation")
    stored = popdb.query(AidDistribution).filter(AidDistribution.id == r1["distribution"].id).first()
    assert stored.location_id == camp_a.id and stored.location_name_snapshot == "Camp A"
    assert stored.household_id == hh.id


def test_distribution_validates_residence_at_date(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    member = hh.members[0]
    # Before residence period starts
    with pytest.raises(ValueError):
        svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                distributed_at=T0 - D, idempotency_key="k-before")
    # Location mismatch at distribution date
    with pytest.raises(ValueError):
        svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_b.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="k-mismatch")
    # Member not in this household at that date (other household's member)
    other = svc.create_household(a["admin1"], head_user_id=a["ben2"].id, initial_location_id=camp_a.id,
                                 effective_at=T0,
                                 initial_members=[{"full_name": "Outsider", "family_relationship": "child"}])
    with pytest.raises(ValueError):
        svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="k-outsider",
                                family_member_id=other.members[0].id)
    # Quantity validation
    with pytest.raises(ValueError):
        svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=0,
                                distributed_at=T0 + 2 * D, idempotency_key="k-zero")
    # Member-level distribution to a genuine member works
    ok = svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                 distributed_at=T0 + 2 * D, idempotency_key="k-member",
                                 family_member_id=member.id)
    assert ok["distribution"].family_member_id == member.id
    assert ok["distribution"].household_id == hh.id


def test_duplicate_receipt_blocked_legit_rounds_allowed(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                            distributed_at=T0 + 2 * D, idempotency_key="r1-key", receipt_reference="RCPT-1")
    with pytest.raises(ValueError):
        svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                distributed_at=T0 + 3 * D, idempotency_key="r1-key2", receipt_reference="RCPT-1")
    # Legitimate second round: new key + new receipt, warning but allowed
    r2 = svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                 distributed_at=T0 + 20 * D, idempotency_key="r2-key", receipt_reference="RCPT-2")
    assert r2["replayed"] is False
    assert r2["warnings"] and "possible duplicate" in r2["warnings"][0]
    assert popdb.query(AidDistribution).filter(AidDistribution.status == "recorded").count() == 2


def test_aggregate_only_household_receives_distribution(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = svc.create_household(a["admin1"], initial_location_id=camp_a.id, effective_at=T0,
                              demographic_counts=[{"age_group": "60+", "sex": "female", "count": 2}])
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    r = svc.record_distribution(a["cw1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="agg-1")
    assert r["distribution"].household_id == hh.id
    assert r["distribution"].family_member_id is None


def test_split_approval_flow(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    member_b = hh.members[1]
    parent_total_before = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + 5 * D)["total"]
    req = svc.request_split(a["cw1"], hh.id, effective_at=T0 + 20 * D, member_ids=[member_b.id],
                            aggregate_allocations=[{"age_group": "5-11", "sex": "female", "count": 2}],
                            destination_location_id=camp_b.id, reason="family_split")
    assert req.status == "pending"
    # Pending must not modify membership yet
    assert member_b.household_id == hh.id
    assert popdb.query(Household).filter(Household.organization_id == a["admin1"].organization_id).count() == 1
    # Case worker cannot approve; approver must differ from requester
    with pytest.raises(PermissionError):
        svc.approve_split(a["cw1"], req.id)
    result = svc.approve_split(a["sup1"], req.id)
    child = result["child"]
    assert result["request"].status == "approved"
    assert child.id != hh.id and child.primary_beneficiary_id is None
    event = popdb.query(HouseholdSplitEvent).filter(HouseholdSplitEvent.child_household_id == child.id).first()
    assert event is not None and event.parent_household_id == hh.id
    popdb.refresh(member_b)
    assert member_b.household_id == child.id  # moved, not copied
    parent_after = svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + 25 * D)
    child_after = svc.get_breakdown(a["admin1"], child.id, as_of=T0 + 25 * D)
    assert parent_after["total"] == parent_total_before - 3  # 1 member + 2 aggregate
    assert child_after["total"] == 3 and child_after["named_members"] == 1 and child_after["aggregate_total"] == 2
    assert child_after["location_id"] == camp_b.id  # members in different locations
    assert svc.location_at(a["admin1"], hh.id, T0 + 25 * D).location_id == camp_a.id
    # Historical view before split still shows everyone in the parent
    assert svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + 10 * D)["total"] == parent_total_before
    # Double approval rejected
    with pytest.raises(ValueError):
        svc.approve_split(a["sup1"], req.id)


def test_split_rejection_and_separation_of_duties(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    member = hh.members[0]
    req = svc.request_split(a["sup1"], hh.id, effective_at=T0 + 20 * D, member_ids=[member.id],
                            destination_location_id=camp_b.id)
    with pytest.raises(PermissionError):
        svc.approve_split(a["sup1"], req.id)  # requester cannot approve own request
    rejected = svc.reject_split(a["admin1"], req.id, "insufficient documentation")
    assert rejected.status == "rejected"
    popdb.refresh(member)
    assert member.household_id == hh.id
    assert popdb.query(HouseholdSplitEvent).count() == 0
    with pytest.raises(ValueError):
        svc.approve_split(a["admin1"], req.id)


def test_split_rollback_on_failure(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)  # bucket 5-11/female = 3
    member = hh.members[0]
    req = svc.request_split(a["cw1"], hh.id, effective_at=T0 + 20 * D, member_ids=[member.id],
                            aggregate_allocations=[{"age_group": "5-11", "sex": "female", "count": 3}],
                            destination_location_id=camp_b.id)
    # Drain the bucket before approval (valid operation at T0+5)
    svc.set_demographic_counts(a["admin1"], hh.id,
                               [{"age_group": "5-11", "sex": "female", "count": 1}], T0 + 5 * D)
    households_before = popdb.query(Household).count()
    with pytest.raises(ValueError):
        svc.approve_split(a["sup1"], req.id)
    # Nothing partially applied: no child, member unmoved, request still pending
    assert popdb.query(Household).count() == households_before
    popdb.refresh(member)
    assert member.household_id == hh.id
    fresh_req = svc.get_split_request(a["sup1"], req.id)
    assert fresh_req.status == "pending"
    assert popdb.query(HouseholdSplitEvent).count() == 0
    assert svc.get_breakdown(a["admin1"], hh.id, as_of=T0 + 25 * D)["aggregate_total"] == 1


def test_transfer_member_to_existing_household_other_location(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh1 = _mixed_household(svc, a["admin1"], a, camp_a)
    hh2 = svc.create_household(a["admin1"], head_user_id=a["ben2"].id,
                               initial_location_id=camp_b.id, effective_at=T0)
    member = hh1.members[0]
    svc.transfer_member(a["sup1"], member.id, hh2.id, T0 + 15 * D)
    popdb.refresh(member)
    assert member.household_id == hh2.id
    assert svc.get_breakdown(a["admin1"], hh1.id, as_of=T0 + 20 * D)["named_members"] == 1
    assert svc.get_breakdown(a["admin1"], hh2.id, as_of=T0 + 20 * D)["named_members"] == 1
    # Residence differs by household at the same date
    assert svc.location_at(a["admin1"], hh1.id, T0 + 20 * D).location_id == camp_a.id
    assert svc.location_at(a["admin1"], hh2.id, T0 + 20 * D).location_id == camp_b.id
    # Historical membership preserved
    assert svc.get_breakdown(a["admin1"], hh1.id, as_of=T0 + 10 * D)["named_members"] == 2


def test_cross_tenant_access_denial(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    with pytest.raises(PermissionError):
        svc.get_breakdown(a["cw2"], hh.id, as_of=T0 + D)
    with pytest.raises(PermissionError):
        svc.record_movement(a["cw2"], hh.id, camp_a.id, T0 + 30 * D)
    with pytest.raises(PermissionError):
        svc.create_location(a["admin1"], organization_id=a["admin2"].organization_id,
                            location_type="camp", name="X", code="XORG")
    # Org2 household cannot receive org1 campaign distribution
    org2_camp = svc.create_location(a["admin2"], location_type="camp", name="Camp O2", code="O2C")
    hh2 = svc.create_household(a["admin2"], head_user_id=a["ben2"].__class__ and _user(popdb, "ben3@example.com").id,
                               initial_location_id=org2_camp.id, effective_at=T0) \
        if _user(popdb, "ben3@example.com") else None
    with pytest.raises(PermissionError):
        svc.record_distribution(a["cw1"], campaign.id, item.id, hh2.id, org2_camp.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="cross-1")
    # Platform admin gets no implicit org scope
    with pytest.raises(ValueError):
        svc.create_location(a["platform"], location_type="camp", name="P", code="P1")
    ok = svc.create_location(a["platform"], organization_id=a["admin1"].organization_id,
                             location_type="camp", name="P", code="P1")
    assert ok.organization_id == a["admin1"].organization_id


def test_unauthorized_role_access(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, _ = _locations(svc, a["admin1"])
    hh = _mixed_household(svc, a["admin1"], a, camp_a)
    with pytest.raises(PermissionError):
        svc.create_location(a["ben1"], location_type="camp", name="X", code="B1")
    with pytest.raises(PermissionError):
        svc.create_location(a["cw1"], location_type="camp", name="X", code="B2")
    with pytest.raises(PermissionError):
        svc.create_household(a["cw1"], initial_location_id=camp_a.id, effective_at=T0)
    with pytest.raises(PermissionError):
        svc.create_campaign(a["cw1"], name="X", code="CX")
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    with pytest.raises(PermissionError):
        svc.record_distribution(a["ben1"], campaign.id, item.id, hh.id, camp_a.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="unauth-1")
    # Draft campaign cannot receive distributions
    draft = svc.create_campaign(a["admin1"], name="Draft", code="DRAFT1", starts_at=T0)
    ditem = svc.create_item(a["admin1"], draft.id, item_name="X", unit="household")
    with pytest.raises(ValueError):
        svc.record_distribution(a["cw1"], draft.id, ditem.id, hh.id, camp_a.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="draft-1")


def test_void_and_coverage_reports(popdb, client, seed):
    svc, a = _svc(popdb), _actors(popdb)
    _, _, _, camp_a, camp_b = _locations(svc, a["admin1"])
    hh1 = _mixed_household(svc, a["admin1"], a, camp_a, head_email="ben1@example.com")
    hh2 = svc.create_household(a["admin1"], head_user_id=a["ben2"].id,
                               initial_location_id=camp_b.id, effective_at=T0)
    hh3 = svc.create_household(a["admin1"], initial_location_id=camp_a.id, effective_at=T0,
                               demographic_counts=[{"age_group": "18-24", "sex": "male", "count": 2}])
    campaign, item = _setup_campaign(svc, a["admin1"], camp_a)
    r = svc.record_distribution(a["cw1"], campaign.id, item.id, hh1.id, camp_a.id, quantity=1,
                                distributed_at=T0 + 2 * D, idempotency_key="cov-1")
    cov = svc.distribution_coverage(a["sup1"], campaign.id)
    # Denominator: households resident in Camp A subtree at campaign start.
    assert set(cov["denominator_household_ids"]) == {hh1.id, hh3.id}
    assert cov["received_household_ids"] == [hh1.id]
    assert cov["not_received_household_ids"] == [hh3.id]
    # Void preserves the row but removes it from coverage
    voided = svc.void_distribution(a["sup1"], r["distribution"].id, "entered in error")
    assert voided.status == "voided"
    assert popdb.query(AidDistribution).filter(AidDistribution.id == voided.id).count() == 1
    cov2 = svc.distribution_coverage(a["sup1"], campaign.id)
    assert cov2["received_count"] == 0
    # Population by location at a historical date
    pop = svc.population_by_location(a["admin1"], as_of=T0 + D)
    by_loc = {row["location_id"]: row for row in pop}
    assert by_loc[camp_a.id]["total"] == 6 + 2  # hh1 mixed (6) + hh3 aggregate (2)
    assert by_loc[camp_b.id]["total"] == 1      # hh2 head only
    _ = hh2
