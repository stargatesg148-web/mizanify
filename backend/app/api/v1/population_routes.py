"""POP-003 Population & Distribution API routes.

Thin handlers only: validate input via schemas, obtain the authenticated
actor, delegate every business rule to PopulationService, and map service
errors to HTTP codes (PermissionError->403, not-found->404,
duplicate/conflict->409, other validation->400). Included after the legacy
router in main.py, so legacy /households/{id} and /households/{id}/members
routes keep matching first (documented compatibility choice).
"""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models import User, HouseholdDemographicCount
from app.services.population_service import PopulationService
from app.schemas import (
    LocationCreate, LocationUpdate, LocationResponse,
    PopulationHouseholdCreate, PopulationHouseholdResponse,
    PersonCreate, PersonUpdate, PersonResponse,
    MembershipAddRequest, MembershipTransferRequest, MembershipCloseRequest,
    MembershipHistoryResponse, MovementCreate, MovementResponse,
    DemographicCountsUpdate, SplitCreate, SplitRejectRequest, SplitRequestResponse,
    CampaignCreate, CampaignResponse, DistributionItemCreate, DistributionItemResponse,
    DistributionCreate, DistributionResponse, DistributionCreateResult,
    DistributionVoidRequest,
)

router = APIRouter(tags=["population"])


def _svc(db: Session) -> PopulationService:
    return PopulationService(db)


def _raise(exc: Exception):
    msg = str(exc)
    if isinstance(exc, PermissionError):
        raise HTTPException(status_code=403, detail=msg)
    low = msg.lower()
    if "not found" in low:
        raise HTTPException(status_code=404, detail=msg)
    if "duplicate" in low or "already" in low:
        raise HTTPException(status_code=409, detail=msg)
    raise HTTPException(status_code=400, detail=msg)


# ---------------- Locations ----------------
@router.post("/locations", response_model=LocationResponse, status_code=201)
def create_location(payload: LocationCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        loc = _svc(db).create_location(
            current_user, organization_id=payload.organization_id, parent_id=payload.parent_id,
            location_type=payload.location_type, name=payload.name, code=payload.code,
            name_en=payload.name_en, description=payload.description)
        return loc
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/locations", response_model=List[LocationResponse])
def list_locations(organization_id: Optional[int] = Query(None), parent_id: Optional[int] = Query(None),
                   location_type: Optional[str] = Query(None), active_only: bool = Query(False),
                   current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).list_locations(current_user, organization_id=organization_id, parent_id=parent_id,
                                       location_type=location_type, active_only=active_only)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/locations/{location_id}", response_model=LocationResponse)
def get_location(location_id: int, organization_id: Optional[int] = Query(None),
                 current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).get_location(current_user, location_id, organization_id=organization_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.put("/locations/{location_id}", response_model=LocationResponse)
def update_location(location_id: int, payload: LocationUpdate, organization_id: Optional[int] = Query(None),
                    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).update_location(current_user, location_id, payload.model_dump(exclude_unset=True),
                                        organization_id=organization_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/locations/{location_id}/deactivate", response_model=LocationResponse)
def deactivate_location(location_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).deactivate_location(current_user, location_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Households ----------------
@router.post("/households", response_model=PopulationHouseholdResponse, status_code=201)
def create_household(payload: PopulationHouseholdCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        hh = _svc(db).create_household(
            current_user, organization_id=payload.organization_id, head_user_id=payload.head_user_id,
            initial_location_id=payload.initial_location_id, effective_at=payload.effective_at,
            demographic_counts=[b.model_dump() for b in payload.demographic_counts],
            initial_members=[m.model_dump() for m in payload.initial_members],
            contact_phone=payload.contact_phone, contact_email=payload.contact_email,
            address=payload.address, city=payload.city, district=payload.district,
            housing_type=payload.housing_type, housing_status=payload.housing_status,
            living_conditions=payload.living_conditions)
        return hh
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/households", response_model=List[PopulationHouseholdResponse])
def list_households(organization_id: Optional[int] = Query(None), status_filter: Optional[str] = Query(None, alias="status"),
                    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).list_households(current_user, organization_id=organization_id, status=status_filter)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/households/{household_id}/breakdown")
def household_breakdown(household_id: int, as_of: Optional[datetime] = Query(None),
                        current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).get_breakdown(current_user, household_id, as_of=as_of)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/households/{household_id}/demographic-counts", response_model=List[dict])
def get_demographic_counts(household_id: int, as_of: Optional[datetime] = Query(None),
                           current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        rows = _svc(db).get_demographic_counts(current_user, household_id, as_of=as_of)
        return [{"id": r.id, "household_id": r.household_id, "age_group": r.age_group, "sex": r.sex,
                 "count": r.count, "effective_from": r.effective_from, "effective_to": r.effective_to}
                for r in rows]
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.put("/households/{household_id}/demographic-counts", response_model=List[dict])
def set_demographic_counts(household_id: int, payload: DemographicCountsUpdate,
                           current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        rows = _svc(db).set_demographic_counts(
            current_user, household_id, [b.model_dump() for b in payload.buckets],
            payload.effective_at, source=payload.source)
        return [{"id": r.id, "household_id": r.household_id, "age_group": r.age_group, "sex": r.sex,
                 "count": r.count, "effective_from": r.effective_from, "effective_to": r.effective_to}
                for r in rows]
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Persons & membership ----------------
@router.post("/persons", response_model=PersonResponse, status_code=201)
def register_person(payload: PersonCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        data = payload.model_dump(exclude={"organization_id", "household_id", "linked_user_id", "effective_at"})
        return _svc(db).register_person(
            current_user, organization_id=payload.organization_id, household_id=payload.household_id,
            linked_user_id=payload.linked_user_id, effective_at=payload.effective_at, person_data=data)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/persons", response_model=List[PersonResponse])
def list_persons(organization_id: Optional[int] = Query(None), household_id: Optional[int] = Query(None),
                 search: Optional[str] = Query(None),
                 current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).list_persons(current_user, organization_id=organization_id,
                                     household_id=household_id, search=search)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/persons/{person_id}", response_model=PersonResponse)
def get_person(person_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).get_person(current_user, person_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.put("/persons/{person_id}", response_model=PersonResponse)
def update_person(person_id: int, payload: PersonUpdate, organization_id: Optional[int] = Query(None),
                  current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).update_person(current_user, person_id, payload.model_dump(exclude_unset=True),
                                      organization_id=organization_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/persons/{person_id}/deactivate", response_model=PersonResponse)
def deactivate_person(person_id: int, organization_id: Optional[int] = Query(None),
                      current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).deactivate_person(current_user, person_id, organization_id=organization_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/persons/{person_id}/memberships", response_model=List[MembershipHistoryResponse])
def person_memberships(person_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).person_membership_history(current_user, person_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/memberships", response_model=MembershipHistoryResponse, status_code=201)
def add_membership(payload: MembershipAddRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).add_membership(current_user, payload.person_id, payload.household_id,
                                       effective_at=payload.effective_at,
                                       family_relationship=payload.family_relationship, reason=payload.reason)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/memberships/transfer", response_model=MembershipHistoryResponse)
def transfer_membership(payload: MembershipTransferRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).transfer_member(current_user, payload.person_id, payload.to_household_id,
                                        payload.effective_at or datetime.utcnow(), reason=payload.reason or "transfer")
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/memberships/close", response_model=MembershipHistoryResponse)
def close_membership(payload: MembershipCloseRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).close_membership(current_user, payload.person_id,
                                         effective_at=payload.effective_at, reason=payload.reason or "left")
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Movements ----------------
@router.post("/households/{household_id}/movements", response_model=MovementResponse, status_code=201)
def record_movement(household_id: int, payload: MovementCreate,
                    current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).record_movement(current_user, household_id, payload.location_id, payload.effective_at,
                                        reason=payload.reason, source=payload.source, source_detail=payload.source_detail)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/households/{household_id}/movements", response_model=List[MovementResponse])
def movement_history(household_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).movement_history(current_user, household_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Splits ----------------
@router.post("/households/{household_id}/split-requests", response_model=SplitRequestResponse, status_code=201)
def request_split(household_id: int, payload: SplitCreate,
                  current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).request_split(
            current_user, household_id, effective_at=payload.effective_at, member_ids=payload.member_ids,
            aggregate_allocations=[b.model_dump() for b in payload.aggregate_allocations],
            proposed_head_user_id=payload.proposed_head_user_id,
            destination_location_id=payload.destination_location_id,
            reason=payload.reason, source=payload.source, notes=payload.notes)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/split-requests/{request_id}", response_model=SplitRequestResponse)
def get_split_request(request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).get_split_request(current_user, request_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/split-requests/{request_id}/approve", response_model=PopulationHouseholdResponse)
def approve_split(request_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        result = _svc(db).approve_split(current_user, request_id)
        return result["child"]
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/split-requests/{request_id}/reject", response_model=SplitRequestResponse)
def reject_split(request_id: int, payload: SplitRejectRequest,
                 current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).reject_split(current_user, request_id, payload.rejection_reason)
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Campaigns & items ----------------
@router.post("/distribution-campaigns", response_model=CampaignResponse, status_code=201)
def create_campaign(payload: CampaignCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).create_campaign(current_user, name=payload.name, code=payload.code,
                                        organization_id=payload.organization_id, location_id=payload.location_id,
                                        starts_at=payload.starts_at, ends_at=payload.ends_at, description=payload.description)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/distribution-campaigns", response_model=List[CampaignResponse])
def list_campaigns(organization_id: Optional[int] = Query(None), status_filter: Optional[str] = Query(None, alias="status"),
                   current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).list_campaigns(current_user, organization_id=organization_id, status=status_filter)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/distribution-campaigns/{campaign_id}", response_model=CampaignResponse)
def get_campaign(campaign_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).get_campaign(current_user, campaign_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/distribution-campaigns/{campaign_id}/activate", response_model=CampaignResponse)
def activate_campaign(campaign_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).activate_campaign(current_user, campaign_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/distribution-campaigns/{campaign_id}/close", response_model=CampaignResponse)
def close_campaign(campaign_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).close_campaign(current_user, campaign_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/distribution-campaigns/{campaign_id}/items", response_model=DistributionItemResponse, status_code=201)
def create_item(campaign_id: int, payload: DistributionItemCreate,
                current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).create_item(current_user, campaign_id, item_name=payload.item_name, unit=payload.unit,
                                    planned_quantity=payload.planned_quantity, service_id=payload.service_id,
                                    notes=payload.notes)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/distribution-campaigns/{campaign_id}/items", response_model=List[DistributionItemResponse])
def list_items(campaign_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).list_items(current_user, campaign_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Distributions ----------------
@router.post("/distributions", response_model=DistributionCreateResult, status_code=201)
def record_distribution(payload: DistributionCreate, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        result = _svc(db).record_distribution(
            current_user, payload.campaign_id, payload.item_id, payload.household_id, payload.location_id,
            quantity=payload.quantity, distributed_at=payload.distributed_at,
            idempotency_key=payload.idempotency_key, family_member_id=payload.family_member_id,
            receipt_reference=payload.receipt_reference,
            assistance_request_id=payload.assistance_request_id, notes=payload.notes)
        return DistributionCreateResult(
            distribution=DistributionResponse.model_validate(result["distribution"]),
            replayed=result["replayed"], warnings=result["warnings"])
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/distributions", response_model=List[DistributionResponse])
def list_distributions(organization_id: Optional[int] = Query(None), campaign_id: Optional[int] = Query(None),
                       household_id: Optional[int] = Query(None), status_filter: Optional[str] = Query(None, alias="status"),
                       current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).list_distributions(current_user, organization_id=organization_id, campaign_id=campaign_id,
                                           household_id=household_id, status=status_filter)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/distributions/{distribution_id}", response_model=DistributionResponse)
def get_distribution(distribution_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).get_distribution(current_user, distribution_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.post("/distributions/{distribution_id}/void", response_model=DistributionResponse)
def void_distribution(distribution_id: int, payload: DistributionVoidRequest,
                      current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).void_distribution(current_user, distribution_id, payload.void_reason)
    except (PermissionError, ValueError) as e:
        _raise(e)


# ---------------- Reports ----------------
@router.get("/reports/population/by-location")
def population_by_location(organization_id: Optional[int] = Query(None), location_id: Optional[int] = Query(None),
                           as_of: Optional[datetime] = Query(None),
                           current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).population_by_location(current_user, organization_id=organization_id, as_of=as_of, location_id=location_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/reports/population/historical")
def population_historical(as_of: datetime = Query(...), organization_id: Optional[int] = Query(None),
                          location_id: Optional[int] = Query(None),
                          current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).population_by_location(current_user, organization_id=organization_id, as_of=as_of, location_id=location_id)
    except (PermissionError, ValueError) as e:
        _raise(e)


@router.get("/reports/distributions/coverage")
def distribution_coverage(campaign_id: int = Query(...),
                          current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    try:
        return _svc(db).distribution_coverage(current_user, campaign_id)
    except (PermissionError, ValueError) as e:
        _raise(e)
