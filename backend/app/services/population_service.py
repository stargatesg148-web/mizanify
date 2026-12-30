"""POP-002 Population & Distribution service layer.

Service-layer foundation only: no routes, no migrations. All writes run in
the caller's session transaction and commit atomically; audit events are
added with the existing AuditEvent table (no schema change to audit_events
in this task -- organization_id on audit events remains a deferred design
item requiring a future migration).

Tenant isolation: organization is always derived from the authenticated
actor (platform_admin must supply it explicitly -- no extra platform
permissions are assumed). PermissionError = role/org violation,
ValueError = validation/state violation.
"""
import json
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session

from app.models import (
    User, UserRole, Household, FamilyMember, AuditEvent, Location,
    HouseholdLocationPeriod, HouseholdDemographicCount,
    HouseholdMembershipHistory, HouseholdSplitRequest, HouseholdSplitEvent,
    DistributionCampaign, DistributionItem, AidDistribution,
    AssistanceRequest,
)

AGE_GROUPS = ["0-4", "5-11", "12-17", "18-24", "25-59", "60+", "unknown"]
SEXES = ["female", "male", "unknown"]
LOCATION_TYPES = ["camp", "settlement", "area", "district", "governorate", "country", "other"]
STAFF_ROLES = (UserRole.CASE_WORKER, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)


def _to_naive_utc(dt):
    """POP-005: web clients send timezone-aware ISO timestamps (JS
    toISOString() ends with 'Z'); SQLite stores naive UTC. Normalize aware
    values to naive UTC so comparisons with stored periods never raise
    TypeError (previously HTTP 500 on movements/distributions)."""
    if dt is not None and getattr(dt, "tzinfo", None) is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def age_group_for_dob(dob, at: datetime) -> str:
    if dob is None:
        return "unknown"
    age = at.year - dob.year - ((at.month, at.day) < (dob.month, dob.day))
    if age < 0:
        return "unknown"
    if age <= 4:
        return "0-4"
    if age <= 11:
        return "5-11"
    if age <= 17:
        return "12-17"
    if age <= 24:
        return "18-24"
    if age <= 59:
        return "25-59"
    return "60+"


class PopulationService:
    def __init__(self, db: Session):
        self.db = db

    # ---------- helpers ----------
    def _log_audit(self, user: User, action: str, resource_type: str, resource_id: Optional[int], details: str):
        self.db.add(AuditEvent(user_id=user.id, action=action, resource_type=resource_type,
                               resource_id=resource_id, details=details, success=True))

    @staticmethod
    def _require_role(actor: User, *roles: UserRole):
        if actor.role not in roles:
            raise PermissionError(f"role {actor.role} may not perform this operation")

    def _actor_org(self, actor: User, organization_id: Optional[int] = None) -> int:
        if actor.role == UserRole.PLATFORM_ADMIN:
            if organization_id is None:
                raise ValueError("platform_admin must specify organization_id explicitly")
            return organization_id
        if actor.organization_id is None:
            raise PermissionError("actor is not associated with an organization")
        if organization_id is not None and organization_id != actor.organization_id:
            raise PermissionError("organization_id does not match actor organization")
        return actor.organization_id

    def _scoped_household(self, actor: User, household_id: int) -> Household:
        hh = self.db.query(Household).filter(Household.id == household_id).first()
        if hh is None:
            raise ValueError("household not found")
        if actor.role == UserRole.PLATFORM_ADMIN:
            return hh
        if actor.role == UserRole.BENEFICIARY:
            if hh.primary_beneficiary_id != actor.id:
                raise PermissionError("beneficiary may only access own household")
            return hh
        if hh.organization_id is None or actor.organization_id != hh.organization_id:
            raise PermissionError("household belongs to another organization")
        return hh

    def _scoped_location(self, actor: User, location_id: int, organization_id: Optional[int] = None) -> Location:
        loc = self.db.query(Location).filter(Location.id == location_id).first()
        if loc is None:
            raise ValueError("location not found")
        org = self._actor_org(actor, organization_id)
        if loc.organization_id != org:
            raise PermissionError("location belongs to another organization")
        return loc

    @staticmethod
    def _covers(row_from, row_to, at: datetime) -> bool:
        row_from, row_to, at = _to_naive_utc(row_from), _to_naive_utc(row_to), _to_naive_utc(at)
        return row_from <= at and (row_to is None or at < row_to)

    def _period_covering(self, household_id: int, at: datetime):
        rows = (self.db.query(HouseholdLocationPeriod)
                .filter(HouseholdLocationPeriod.household_id == household_id)
                .order_by(HouseholdLocationPeriod.effective_from.asc()).all())
        for r in rows:
            if self._covers(r.effective_from, r.effective_to, at):
                return r
        return None

    def _memberships_covering(self, household_id: int, at: datetime):
        rows = (self.db.query(HouseholdMembershipHistory)
                .filter(HouseholdMembershipHistory.household_id == household_id)
                .order_by(HouseholdMembershipHistory.effective_from.asc()).all())
        return [r for r in rows if self._covers(r.effective_from, r.effective_to, at)]

    def _open_membership_for_member(self, member_id: int):
        return (self.db.query(HouseholdMembershipHistory)
                .filter(HouseholdMembershipHistory.family_member_id == member_id,
                        HouseholdMembershipHistory.effective_to.is_(None)).first())

    def _new_household_reference(self) -> str:
        year = datetime.utcnow().year
        n = self.db.query(Household).count() + 1
        while True:
            ref = f"HH-{year}-{n:06d}"
            if not self.db.query(Household).filter(Household.household_reference == ref).first():
                return ref
            n += 1

    def _validate_bucket(self, age_group, sex, count):
        if age_group not in AGE_GROUPS:
            raise ValueError(f"invalid age_group {age_group!r}")
        if sex not in SEXES:
            raise ValueError(f"invalid sex {sex!r}")
        if count is None or int(count) < 0:
            raise ValueError("count must be >= 0")

    # ---------- POP-003 person identity helpers ----------
    @staticmethod
    def _norm_name(name) -> str:
        return " ".join(str(name or "").strip().lower().split())

    @staticmethod
    def _norm_gender(gender):
        if gender is None:
            return None
        g = str(gender).strip().lower()
        return g or None

    def _validate_gender(self, gender):
        g = self._norm_gender(gender)
        if g is not None and g not in ("male", "female", "other", "unknown"):
            raise ValueError(f"invalid gender {gender!r}")
        return g

    def _validate_linked_user(self, org: int, linked_user_id):
        if linked_user_id is None:
            return None
        u = self.db.query(User).filter(User.id == linked_user_id).first()
        if u is None:
            raise ValueError("linked user not found")
        if u.organization_id != org:
            raise PermissionError("linked user belongs to another organization")
        if u.role != UserRole.BENEFICIARY:
            raise ValueError("linked user must be a beneficiary account")
        return u

    def _check_duplicate_person(self, org: int, full_name, date_of_birth, gender,
                                national_id, linked_user_id, exclude_id=None,
                                household_id=None):
        """Prevent accidental duplicates within an organization.

        Names alone never establish identity: hard blocks require a national
        ID match, an already-linked account, or (normalized name + exact
        date of birth). With unknown DOB, only a same-household
        name+gender match blocks (suspected duplicate registration).
        """
        if linked_user_id is not None:
            q = (self.db.query(FamilyMember)
                 .filter(FamilyMember.organization_id == org,
                         FamilyMember.user_id == linked_user_id))
            if exclude_id:
                q = q.filter(FamilyMember.id != exclude_id)
            if q.first():
                raise ValueError("duplicate person: linked account already linked to another person in organization")
        nid = str(national_id).strip() if national_id else None
        if nid:
            q = (self.db.query(FamilyMember)
                 .filter(FamilyMember.organization_id == org,
                         FamilyMember.national_id == nid))
            if exclude_id:
                q = q.filter(FamilyMember.id != exclude_id)
            if q.first():
                raise ValueError("duplicate person: national_id already registered in organization")
        target_name = self._norm_name(full_name)
        target_gender = self._norm_gender(gender)
        if date_of_birth is not None:
            dob_date = date_of_birth.date() if hasattr(date_of_birth, "date") else date_of_birth
            rows = self.db.query(FamilyMember).filter(FamilyMember.organization_id == org).all()
            for r in rows:
                if exclude_id and r.id == exclude_id:
                    continue
                if r.date_of_birth is None:
                    continue
                r_dob = r.date_of_birth.date() if hasattr(r.date_of_birth, "date") else r.date_of_birth
                if r_dob != dob_date:
                    continue
                if self._norm_name(r.full_name) != target_name:
                    continue
                r_gender = self._norm_gender(r.gender)
                if target_gender is None or r_gender is None or r_gender == target_gender:
                    raise ValueError("duplicate person: same normalized name and date of birth in organization")
        elif household_id is not None:
            rows = (self.db.query(FamilyMember)
                    .filter(FamilyMember.organization_id == org,
                            FamilyMember.household_id == household_id,
                            FamilyMember.member_status == "active").all())
            for r in rows:
                if exclude_id and r.id == exclude_id:
                    continue
                if self._norm_name(r.full_name) != target_name:
                    continue
                r_gender = self._norm_gender(r.gender)
                if target_gender is None or r_gender is None or r_gender == target_gender:
                    raise ValueError("duplicate person: same named household member with unknown date of birth")

    def ensure_no_duplicate_person(self, org: int, full_name, date_of_birth=None, gender=None,
                                   national_id=None, linked_user_id=None, exclude_id=None,
                                   household_id=None):
        """Public duplicate-person guard (POP-004) so legacy routes enforce
        the same identity rules as the population service, with HTTP 409
        mapping at the route layer. exclude_id supports self-exclusion on
        updates."""
        self._check_duplicate_person(org, full_name, date_of_birth, gender,
                                     national_id, linked_user_id,
                                     exclude_id=exclude_id, household_id=household_id)

    # ---------- locations ----------
    def create_location(self, actor: User, organization_id: Optional[int] = None, parent_id: Optional[int] = None,
                        location_type: str = None, name: str = None, code: str = None,
                        name_en: Optional[str] = None, description: Optional[str] = None) -> Location:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        org = self._actor_org(actor, organization_id)
        if location_type not in LOCATION_TYPES:
            raise ValueError(f"invalid location_type {location_type!r}")
        if not name or not code:
            raise ValueError("name and code are required")
        if parent_id is not None:
            parent = self.db.query(Location).filter(Location.id == parent_id).first()
            if parent is None:
                raise ValueError("parent location not found")
            if parent.organization_id != org:
                raise PermissionError("parent location belongs to another organization")
            if not parent.is_active:
                raise ValueError("parent location is inactive")
        if self.db.query(Location).filter(Location.organization_id == org, Location.code == code).first():
            raise ValueError("location code already exists in organization")
        loc = Location(organization_id=org, parent_id=parent_id, location_type=location_type,
                       name=name, name_en=name_en, code=code, description=description,
                       is_active=True, created_by=actor.id)
        self.db.add(loc)
        self.db.flush()
        self._log_audit(actor, "location_created", "location", loc.id, f"Created location {code} org={org}")
        self.db.commit()
        self.db.refresh(loc)
        return loc

    def get_location(self, actor: User, location_id: int, organization_id: Optional[int] = None) -> Location:
        self._require_role(actor, *STAFF_ROLES)
        return self._scoped_location(actor, location_id, organization_id)

    def list_locations(self, actor: User, organization_id: Optional[int] = None,
                       parent_id: Optional[int] = None, location_type: Optional[str] = None,
                       active_only: bool = False) -> List[Location]:
        self._require_role(actor, *STAFF_ROLES)
        org = self._actor_org(actor, organization_id)
        q = self.db.query(Location).filter(Location.organization_id == org)
        if parent_id is not None:
            q = q.filter(Location.parent_id == parent_id)
        if location_type is not None:
            q = q.filter(Location.location_type == location_type)
        if active_only:
            q = q.filter(Location.is_active.is_(True))
        return q.order_by(Location.name.asc()).all()

    def update_location_parent(self, actor: User, location_id: int, new_parent_id: Optional[int]) -> Location:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        loc = self._scoped_location(actor, location_id)
        if new_parent_id is not None:
            if new_parent_id == location_id:
                raise ValueError("location cannot be its own parent")
            parent = self.db.query(Location).filter(Location.id == new_parent_id).first()
            if parent is None:
                raise ValueError("parent location not found")
            if parent.organization_id != loc.organization_id:
                raise PermissionError("parent location belongs to another organization")
            if not parent.is_active:
                raise ValueError("parent location is inactive")
            # cycle check: walk ancestors of new parent
            seen, cur = set(), parent
            while cur is not None:
                if cur.id == location_id:
                    raise ValueError("parent assignment would create a cycle")
                if cur.id in seen:
                    break
                seen.add(cur.id)
                cur = self.db.query(Location).filter(Location.id == cur.parent_id).first() if cur.parent_id else None
        loc.parent_id = new_parent_id
        loc.updated_at = datetime.utcnow()
        self._log_audit(actor, "location_parent_updated", "location", loc.id, f"parent_id={new_parent_id}")
        self.db.commit()
        self.db.refresh(loc)
        return loc

    def deactivate_location(self, actor: User, location_id: int) -> Location:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        loc = self._scoped_location(actor, location_id)
        loc.is_active = False
        loc.updated_at = datetime.utcnow()
        self._log_audit(actor, "location_deactivated", "location", loc.id, "deactivated (history preserved)")
        self.db.commit()
        self.db.refresh(loc)
        return loc

    def descendant_location_ids(self, location_id: int) -> List[int]:
        result, queue = [], [location_id]
        while queue:
            cur = queue.pop(0)
            result.append(cur)
            children = self.db.query(Location).filter(Location.parent_id == cur).all()
            queue.extend(c.id for c in children)
        return result

    # ---------- households (hybrid) ----------
    def create_household(self, actor: User, organization_id: Optional[int] = None,
                         head_user_id: Optional[int] = None, initial_location_id: Optional[int] = None,
                         effective_at: Optional[datetime] = None,
                         demographic_counts: Optional[List[Dict[str, Any]]] = None,
                         initial_members: Optional[List[Dict[str, Any]]] = None,
                         contact_phone=None, contact_email=None, address=None, city=None,
                         district=None, housing_type=None, housing_status=None,
                         living_conditions=None) -> Household:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        org = self._actor_org(actor, organization_id)
        eff = effective_at or datetime.utcnow()
        head = None
        if head_user_id is not None:
            head = self.db.query(User).filter(User.id == head_user_id).first()
            if head is None:
                raise ValueError("head user not found")
            if head.organization_id != org:
                raise PermissionError("head user belongs to another organization")
            if head.role != UserRole.BENEFICIARY:
                raise ValueError("household head must be a beneficiary user")
        loc = None
        if initial_location_id is not None:
            loc = self.db.query(Location).filter(Location.id == initial_location_id).first()
            if loc is None:
                raise ValueError("initial location not found")
            if loc.organization_id != org:
                raise PermissionError("initial location belongs to another organization")
            if not loc.is_active:
                raise ValueError("initial location is inactive")
        buckets = demographic_counts or []
        seen = set()
        for b in buckets:
            self._validate_bucket(b.get("age_group"), b.get("sex"), b.get("count"))
            key = (b["age_group"], b["sex"])
            if key in seen:
                raise ValueError(f"duplicate demographic bucket {key}")
            seen.add(key)
        try:
            hh = Household(household_reference=self._new_household_reference(),
                           primary_beneficiary_id=head_user_id, organization_id=org,
                           contact_phone=contact_phone, contact_email=contact_email,
                           address=address, city=city, district=district,
                           housing_type=housing_type, housing_status=housing_status,
                           living_conditions=living_conditions,
                           information_status="not_provided", record_status="active")
            self.db.add(hh)
            self.db.flush()
            if head is not None:
                self.db.add(HouseholdMembershipHistory(
                    organization_id=org, household_id=hh.id, head_user_id=head.id,
                    effective_from=eff, effective_to=None, reason="initial",
                    source="registration", recorded_by=actor.id))
            for m in (initial_members or []):
                if not m.get("full_name"):
                    raise ValueError("initial member requires full_name")
                linked = self._validate_linked_user(org, m.get("linked_user_id") or m.get("user_id"))
                gender = self._validate_gender(m.get("gender"))
                self._check_duplicate_person(
                    org, m["full_name"], m.get("date_of_birth"), gender,
                    m.get("national_id"), linked.id if linked else None, household_id=hh.id)
                member = FamilyMember(
                    user_id=linked.id if linked else None, organization_id=org, household_id=hh.id,
                    full_name=m["full_name"], full_name_en=m.get("full_name_en"),
                    family_relationship=m.get("family_relationship"), date_of_birth=m.get("date_of_birth"),
                    gender=gender, national_id=(str(m["national_id"]).strip() if m.get("national_id") else None),
                    has_disability=bool(m.get("has_disability", False)),
                    disability_details=m.get("disability_details"),
                    medical_conditions=m.get("medical_conditions"),
                    is_dependent=bool(m.get("is_dependent", True)),
                    member_status="active", support_needs=m.get("support_needs"), notes=m.get("notes"))
                self.db.add(member)
                self.db.flush()
                self.db.add(HouseholdMembershipHistory(
                    organization_id=org, household_id=hh.id, family_member_id=member.id,
                    effective_from=eff, effective_to=None, reason="initial",
                    source="registration", recorded_by=actor.id))
            for b in buckets:
                if int(b["count"]) == 0:
                    continue
                self.db.add(HouseholdDemographicCount(
                    organization_id=org, household_id=hh.id, age_group=b["age_group"], sex=b["sex"],
                    count=int(b["count"]), effective_from=eff, effective_to=None,
                    source="registration", recorded_by=actor.id))
            if loc is not None:
                self.db.add(HouseholdLocationPeriod(
                    organization_id=org, household_id=hh.id, location_id=loc.id,
                    effective_from=eff, effective_to=None, reason="initial",
                    source="registration", recorded_by=actor.id))
            self._log_audit(actor, "household_created", "household", hh.id,
                            f"Created household {hh.household_reference} org={org} head={head_user_id}")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(hh)
        return hh

    def get_household(self, actor: User, household_id: int) -> Household:
        return self._scoped_household(actor, household_id)

    def list_households(self, actor: User, organization_id: Optional[int] = None,
                        status: Optional[str] = None) -> List[Household]:
        self._require_role(actor, *STAFF_ROLES)
        org = self._actor_org(actor, organization_id)
        q = self.db.query(Household).filter(Household.organization_id == org)
        if status:
            q = q.filter(Household.record_status == status)
        return q.order_by(Household.id.asc()).all()

    def register_member(self, actor: User, household_id: int, member_data: Dict[str, Any],
                        effective_at: Optional[datetime] = None,
                        aggregate_bucket: Optional[Dict[str, Any]] = None) -> FamilyMember:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        hh = self._scoped_household(actor, household_id)
        org = hh.organization_id
        if org is None:
            raise PermissionError("household has no organization")
        eff = effective_at or datetime.utcnow()
        if not member_data.get("full_name"):
            raise ValueError("member requires full_name")
        linked = self._validate_linked_user(org, member_data.get("linked_user_id") or member_data.get("user_id"))
        gender = self._validate_gender(member_data.get("gender"))
        self._check_duplicate_person(
            org, member_data["full_name"], member_data.get("date_of_birth"), gender,
            member_data.get("national_id"), linked.id if linked else None, household_id=hh.id)
        bucket_row = None
        if aggregate_bucket is not None:
            ag, sx = aggregate_bucket.get("age_group"), aggregate_bucket.get("sex")
            self._validate_bucket(ag, sx, 1)
            bucket_row = self._bucket_covering(household_id, ag, sx, eff)
            if bucket_row is None or bucket_row.count < 1:
                raise ValueError("aggregate bucket insufficient for conversion")
        try:
            member = FamilyMember(
                user_id=linked.id if linked else None, organization_id=org, household_id=hh.id,
                full_name=member_data["full_name"], full_name_en=member_data.get("full_name_en"),
                family_relationship=member_data.get("family_relationship"),
                date_of_birth=member_data.get("date_of_birth"), gender=gender,
                national_id=(str(member_data["national_id"]).strip() if member_data.get("national_id") else None),
                has_disability=bool(member_data.get("has_disability", False)),
                disability_details=member_data.get("disability_details"),
                medical_conditions=member_data.get("medical_conditions"),
                is_dependent=bool(member_data.get("is_dependent", True)),
                member_status="active", support_needs=member_data.get("support_needs"),
                notes=member_data.get("notes"))
            self.db.add(member)
            self.db.flush()
            self.db.add(HouseholdMembershipHistory(
                organization_id=org, household_id=hh.id, family_member_id=member.id,
                effective_from=eff, effective_to=None, reason="joined",
                source="registration", recorded_by=actor.id))
            if bucket_row is not None:
                # Naming an aggregate person: decrement bucket, total unchanged.
                if eff <= bucket_row.effective_from:
                    raise ValueError("effective_at must be after bucket start")
                bucket_row.effective_to = eff
                if bucket_row.count - 1 > 0:
                    self.db.add(HouseholdDemographicCount(
                        organization_id=org, household_id=hh.id, age_group=bucket_row.age_group,
                        sex=bucket_row.sex, count=bucket_row.count - 1, effective_from=eff,
                        effective_to=None, source=bucket_row.source, recorded_by=actor.id))
            self._log_audit(actor, "household_member_registered", "household", hh.id,
                            f"member={member.id} converts_aggregate={aggregate_bucket is not None}")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(member)
        return member

    def deactivate_member(self, actor: User, household_id: int, member_id: int,
                          effective_at: Optional[datetime] = None) -> FamilyMember:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        hh = self._scoped_household(actor, household_id)
        eff = effective_at or datetime.utcnow()
        member = (self.db.query(FamilyMember)
                  .filter(FamilyMember.id == member_id, FamilyMember.household_id == household_id).first())
        if member is None:
            raise ValueError("member not found in household")
        row = self._open_membership_for_member(member_id)
        if row is None:
            raise ValueError("member has no open membership")
        if eff <= row.effective_from:
            raise ValueError("effective_at must be after membership start")
        row.effective_to = eff
        member.member_status = "inactive"
        member.updated_at = datetime.utcnow()
        self._log_audit(actor, "household_member_deactivated", "household", hh.id, f"member={member_id}")
        self.db.commit()
        self.db.refresh(member)
        return member

    # ---------- movements ----------
    def record_movement(self, actor: User, household_id: int, location_id: int, effective_at: datetime,
                        reason: Optional[str] = None, source: Optional[str] = None,
                        source_detail: Optional[str] = None) -> HouseholdLocationPeriod:
        self._require_role(actor, UserRole.CASE_WORKER, UserRole.SUPERVISOR,
                           UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        effective_at = _to_naive_utc(effective_at)
        hh = self._scoped_household(actor, household_id)
        org = hh.organization_id
        if org is None:
            raise PermissionError("household has no organization")
        loc = self.db.query(Location).filter(Location.id == location_id).first()
        if loc is None:
            raise ValueError("location not found")
        if loc.organization_id != org:
            raise PermissionError("location belongs to another organization")
        if not loc.is_active:
            raise ValueError("location is inactive")
        periods = (self.db.query(HouseholdLocationPeriod)
                   .filter(HouseholdLocationPeriod.household_id == household_id)
                   .order_by(HouseholdLocationPeriod.effective_from.asc()).all())
        for p in periods:
            if p.effective_from == effective_at:
                raise ValueError("overlapping location period: effective_at already used")
        if periods:
            last = periods[-1]
            if effective_at < last.effective_from:
                raise ValueError("overlapping/backdated location period rejected")
            if last.effective_to is not None and effective_at < last.effective_to:
                raise ValueError("overlapping location period rejected")
            if last.effective_to is None:
                if effective_at <= last.effective_from:
                    raise ValueError("movement must be after current period start")
                last.effective_to = effective_at
        period = HouseholdLocationPeriod(
            organization_id=org, household_id=hh.id, location_id=loc.id,
            effective_from=effective_at, effective_to=None, reason=reason or "relocation",
            source=source, source_detail=source_detail, recorded_by=actor.id)
        self.db.add(period)
        self._log_audit(actor, "household_moved", "household", hh.id,
                        f"location={location_id} at={effective_at.isoformat()} reason={reason}")
        self.db.commit()
        self.db.refresh(period)
        return period

    def location_at(self, actor: User, household_id: int, at: datetime):
        hh = self._scoped_household(actor, household_id)
        return self._period_covering(hh.id, at)

    def movement_history(self, actor: User, household_id: int) -> List[HouseholdLocationPeriod]:
        hh = self._scoped_household(actor, household_id)
        return (self.db.query(HouseholdLocationPeriod)
                .filter(HouseholdLocationPeriod.household_id == hh.id)
                .order_by(HouseholdLocationPeriod.effective_from.asc()).all())

    # ---------- demographic counts ----------
    def _bucket_covering(self, household_id: int, age_group: str, sex: str, at: datetime):
        rows = (self.db.query(HouseholdDemographicCount)
                .filter(HouseholdDemographicCount.household_id == household_id,
                        HouseholdDemographicCount.age_group == age_group,
                        HouseholdDemographicCount.sex == sex)
                .order_by(HouseholdDemographicCount.effective_from.asc()).all())
        for r in rows:
            if self._covers(r.effective_from, r.effective_to, at):
                return r
        return None

    def set_demographic_counts(self, actor: User, household_id: int, buckets: List[Dict[str, Any]],
                               effective_at: datetime, source: Optional[str] = None) -> List[HouseholdDemographicCount]:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        effective_at = _to_naive_utc(effective_at)
        hh = self._scoped_household(actor, household_id)
        org = hh.organization_id
        if org is None:
            raise PermissionError("household has no organization")
        seen = set()
        for b in buckets:
            self._validate_bucket(b.get("age_group"), b.get("sex"), b.get("count"))
            key = (b["age_group"], b["sex"])
            if key in seen:
                raise ValueError(f"duplicate bucket {key}")
            seen.add(key)
        open_rows = (self.db.query(HouseholdDemographicCount)
                     .filter(HouseholdDemographicCount.household_id == household_id,
                             HouseholdDemographicCount.effective_to.is_(None)).all())
        for r in open_rows:
            if effective_at <= r.effective_from:
                raise ValueError("effective_at must be after current bucket start")
        try:
            for r in open_rows:
                r.effective_to = effective_at
            created = []
            for b in buckets:
                if int(b["count"]) == 0:
                    continue
                row = HouseholdDemographicCount(
                    organization_id=org, household_id=hh.id, age_group=b["age_group"], sex=b["sex"],
                    count=int(b["count"]), effective_from=effective_at, effective_to=None,
                    source=source, recorded_by=actor.id)
                self.db.add(row)
                created.append(row)
            self._log_audit(actor, "demographic_counts_set", "household", hh.id,
                            f"buckets={len(buckets)} at={effective_at.isoformat()}")
            self.db.commit()
            for r in created:
                self.db.refresh(r)
            return created
        except Exception:
            self.db.rollback()
            raise

    # ---------- POP-003 person registry ----------
    def _scoped_person(self, actor: User, person_id: int) -> FamilyMember:
        person = self.db.query(FamilyMember).filter(FamilyMember.id == person_id).first()
        if person is None:
            raise ValueError("person not found")
        if actor.role == UserRole.PLATFORM_ADMIN:
            return person
        if actor.role == UserRole.BENEFICIARY:
            if person.user_id == actor.id:
                return person
            # Member (open or current-cache) of a household headed by actor.
            if person.household_id:
                hh = self.db.query(Household).filter(Household.id == person.household_id).first()
                if hh is not None and hh.primary_beneficiary_id == actor.id:
                    return person
            rows = self.db.query(HouseholdMembershipHistory).filter(
                HouseholdMembershipHistory.family_member_id == person.id,
                HouseholdMembershipHistory.effective_to.is_(None)).all()
            for r in rows:
                hh = self.db.query(Household).filter(Household.id == r.household_id).first()
                if hh is not None and hh.primary_beneficiary_id == actor.id:
                    return person
            raise PermissionError("person is not accessible to this beneficiary")
        if person.organization_id is None or actor.organization_id != person.organization_id:
            raise PermissionError("person belongs to another organization")
        return person

    def register_person(self, actor: User, organization_id: Optional[int] = None,
                        household_id: Optional[int] = None, linked_user_id: Optional[int] = None,
                        effective_at: Optional[datetime] = None,
                        person_data: Optional[Dict[str, Any]] = None) -> FamilyMember:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        org = self._actor_org(actor, organization_id)
        data = person_data or {}
        if not data.get("full_name"):
            raise ValueError("person requires full_name")
        gender = self._validate_gender(data.get("gender"))
        linked = self._validate_linked_user(org, linked_user_id)
        hh = None
        if household_id is not None:
            hh = self._scoped_household(actor, household_id)
            if hh.organization_id != org:
                raise PermissionError("household belongs to another organization")
        self._check_duplicate_person(
            org, data["full_name"], data.get("date_of_birth"), gender,
            data.get("national_id"), linked.id if linked else None,
            household_id=hh.id if hh else None)
        eff = effective_at or datetime.utcnow()
        try:
            person = FamilyMember(
                user_id=linked.id if linked else None, organization_id=org,
                household_id=hh.id if hh else None,
                full_name=data["full_name"], full_name_en=data.get("full_name_en"),
                family_relationship=data.get("family_relationship"),
                date_of_birth=data.get("date_of_birth"), gender=gender,
                national_id=(str(data["national_id"]).strip() if data.get("national_id") else None),
                has_disability=bool(data.get("has_disability", False)),
                disability_details=data.get("disability_details"),
                medical_conditions=data.get("medical_conditions"),
                is_dependent=bool(data.get("is_dependent", True)),
                member_status="active", support_needs=data.get("support_needs"), notes=data.get("notes"))
            self.db.add(person)
            self.db.flush()
            if hh is not None:
                self.db.add(HouseholdMembershipHistory(
                    organization_id=org, household_id=hh.id, family_member_id=person.id,
                    effective_from=eff, effective_to=None, reason=data.get("family_relationship") and "joined" or "joined",
                    source="person_registration", recorded_by=actor.id))
            self._log_audit(actor, "person_registered", "person", person.id,
                            f"org={org} household={household_id} linked_user={linked_user_id}")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(person)
        return person

    def get_person(self, actor: User, person_id: int) -> FamilyMember:
        return self._scoped_person(actor, person_id)

    def list_persons(self, actor: User, organization_id: Optional[int] = None,
                     household_id: Optional[int] = None, search: Optional[str] = None) -> List[FamilyMember]:
        self._require_role(actor, *STAFF_ROLES)
        org = self._actor_org(actor, organization_id)
        q = self.db.query(FamilyMember).filter(FamilyMember.organization_id == org)
        if household_id is not None:
            q = q.filter(FamilyMember.household_id == household_id)
        if search:
            like = f"%{search}%"
            q = q.filter(FamilyMember.full_name.ilike(like) | FamilyMember.national_id.ilike(like))
        return q.order_by(FamilyMember.id.asc()).all()

    def update_person(self, actor: User, person_id: int, updates: Dict[str, Any],
                      organization_id: Optional[int] = None) -> FamilyMember:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        org = self._actor_org(actor, organization_id)
        person = self._scoped_person(actor, person_id)
        if person.organization_id != org:
            raise PermissionError("person belongs to another organization")
        allowed = {"full_name", "full_name_en", "family_relationship", "date_of_birth", "gender",
                   "national_id", "linked_user_id", "user_id", "has_disability", "disability_details",
                   "medical_conditions", "is_dependent", "support_needs", "notes"}
        unknown = set(updates) - allowed
        if unknown:
            raise ValueError(f"unknown person fields: {sorted(unknown)}")
        merged = {
            "full_name": updates.get("full_name", person.full_name),
            "date_of_birth": updates["date_of_birth"] if "date_of_birth" in updates else person.date_of_birth,
            "gender": updates["gender"] if "gender" in updates else person.gender,
            "national_id": updates["national_id"] if "national_id" in updates else person.national_id,
        }
        linked_id = updates.get("linked_user_id", updates.get("user_id", person.user_id))
        if "gender" in updates:
            merged["gender"] = self._validate_gender(updates["gender"])
        linked = self._validate_linked_user(org, linked_id) if linked_id is not None else None
        self._check_duplicate_person(
            org, merged["full_name"], merged["date_of_birth"], merged["gender"],
            merged["national_id"], linked.id if linked else None,
            exclude_id=person.id, household_id=person.household_id)
        for key, value in updates.items():
            field = "user_id" if key == "linked_user_id" else key
            if field == "gender":
                value = self._validate_gender(value)
            if field == "national_id" and value:
                value = str(value).strip()
            setattr(person, field, value)
        person.updated_at = datetime.utcnow()
        self._log_audit(actor, "person_updated", "person", person.id, f"fields={sorted(updates.keys())}")
        self.db.commit()
        self.db.refresh(person)
        return person

    def deactivate_person(self, actor: User, person_id: int, organization_id: Optional[int] = None,
                          effective_at: Optional[datetime] = None) -> FamilyMember:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        org = self._actor_org(actor, organization_id)
        person = self._scoped_person(actor, person_id)
        if person.organization_id != org:
            raise PermissionError("person belongs to another organization")
        if person.member_status == "inactive":
            raise ValueError("person already deactivated")
        eff = effective_at or datetime.utcnow()
        open_rows = self.db.query(HouseholdMembershipHistory).filter(
            HouseholdMembershipHistory.family_member_id == person.id,
            HouseholdMembershipHistory.effective_to.is_(None)).all()
        for r in open_rows:
            if eff <= r.effective_from:
                raise ValueError("effective_at must be after membership start")
        for r in open_rows:
            r.effective_to = eff
        person.member_status = "inactive"
        person.household_id = None
        person.updated_at = datetime.utcnow()
        self._log_audit(actor, "person_deactivated", "person", person.id, "memberships closed, record preserved")
        self.db.commit()
        self.db.refresh(person)
        return person

    def add_membership(self, actor: User, person_id: int, household_id: int,
                       effective_at: Optional[datetime] = None,
                       family_relationship: Optional[str] = None,
                       reason: Optional[str] = "joined") -> HouseholdMembershipHistory:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        person = self._scoped_person(actor, person_id)
        hh = self._scoped_household(actor, household_id)
        if hh.organization_id is None or person.organization_id != hh.organization_id:
            raise PermissionError("person and household organizations differ")
        if person.member_status != "active":
            raise ValueError("person is deactivated")
        if self._open_membership_for_member(person.id) is not None:
            raise ValueError("person already has an open household membership; use transfer or close first")
        eff = effective_at or datetime.utcnow()
        row = HouseholdMembershipHistory(
            organization_id=hh.organization_id, household_id=hh.id, family_member_id=person.id,
            effective_from=eff, effective_to=None, reason=reason, source="membership",
            recorded_by=actor.id)
        self.db.add(row)
        person.household_id = hh.id
        if family_relationship is not None:
            person.family_relationship = family_relationship
        person.updated_at = datetime.utcnow()
        self._log_audit(actor, "membership_added", "person", person.id, f"household={hh.id}")
        self.db.commit()
        self.db.refresh(row)
        return row

    def close_membership(self, actor: User, person_id: int,
                         effective_at: Optional[datetime] = None,
                         reason: Optional[str] = "left") -> HouseholdMembershipHistory:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        person = self._scoped_person(actor, person_id)
        row = self._open_membership_for_member(person.id)
        if row is None:
            raise ValueError("person has no open membership")
        eff = effective_at or datetime.utcnow()
        if eff <= row.effective_from:
            raise ValueError("effective_at must be after membership start")
        row.effective_to = eff
        person.household_id = None
        person.updated_at = datetime.utcnow()
        self._log_audit(actor, "membership_closed", "person", person.id, f"household={row.household_id} reason={reason}")
        self.db.commit()
        self.db.refresh(row)
        return row

    def person_membership_history(self, actor: User, person_id: int) -> List[HouseholdMembershipHistory]:
        person = self._scoped_person(actor, person_id)
        return (self.db.query(HouseholdMembershipHistory)
                .filter(HouseholdMembershipHistory.family_member_id == person.id)
                .order_by(HouseholdMembershipHistory.effective_from.asc()).all())

    def update_location(self, actor: User, location_id: int, updates: Dict[str, Any],
                        organization_id: Optional[int] = None) -> Location:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        org = self._actor_org(actor, organization_id)
        loc = self._scoped_location(actor, location_id, org)
        allowed = {"parent_id", "location_type", "name", "name_en", "code", "description"}
        unknown = set(updates) - allowed
        if unknown:
            raise ValueError(f"unknown location fields: {sorted(unknown)}")
        if "parent_id" in updates and updates["parent_id"] is not None:
            new_parent_id = updates["parent_id"]
            if new_parent_id == location_id:
                raise ValueError("location cannot be its own parent")
            parent = self.db.query(Location).filter(Location.id == new_parent_id).first()
            if parent is None:
                raise ValueError("parent location not found")
            if parent.organization_id != org:
                raise PermissionError("parent location belongs to another organization")
            if not parent.is_active:
                raise ValueError("parent location is inactive")
            seen, cur = set(), parent
            while cur is not None:
                if cur.id == location_id:
                    raise ValueError("parent assignment would create a cycle")
                if cur.id in seen:
                    break
                seen.add(cur.id)
                cur = self.db.query(Location).filter(Location.id == cur.parent_id).first() if cur.parent_id else None
        if "location_type" in updates and updates["location_type"] not in LOCATION_TYPES:
            raise ValueError(f"invalid location_type {updates['location_type']!r}")
        if "code" in updates and updates["code"] != loc.code:
            dup = self.db.query(Location).filter(Location.organization_id == org,
                                                  Location.code == updates["code"]).first()
            if dup is not None:
                raise ValueError("location code already exists in organization")
        for k, v in updates.items():
            setattr(loc, k, v)
        loc.updated_at = datetime.utcnow()
        self._log_audit(actor, "location_updated", "location", loc.id, f"fields={sorted(updates.keys())} org={org}")
        self.db.commit()
        self.db.refresh(loc)
        return loc

    # ---------- counting / breakdown ----------
    def _breakdown_for_household(self, hh: Household, at: datetime) -> Dict[str, Any]:
        rows = self._memberships_covering(hh.id, at)
        any_membership = self.db.query(HouseholdMembershipHistory).filter(
            HouseholdMembershipHistory.household_id == hh.id).first()
        age_groups = {g: {"named": 0, "aggregate": 0} for g in AGE_GROUPS}
        if any_membership is None:
            # Legacy fallback: households predating membership history.
            named_head = 1 if hh.primary_beneficiary_id else 0
            if hh.primary_beneficiary_id:
                head = self.db.query(User).filter(User.id == hh.primary_beneficiary_id).first()
                age_groups[age_group_for_dob(head.date_of_birth if head else None, at)]["named"] += 1
            members = (self.db.query(FamilyMember)
                       .filter(FamilyMember.household_id == hh.id, FamilyMember.member_status == "active").all())
            named_members = 0
            for m in members:
                # POP-004: the head's own linked person record represents the
                # head, who is already counted once above; never count twice.
                if hh.primary_beneficiary_id and m.user_id == hh.primary_beneficiary_id:
                    continue
                named_members += 1
                age_groups[age_group_for_dob(m.date_of_birth, at)]["named"] += 1
        else:
            head_ids = []
            for r in rows:
                if r.head_user_id is not None and r.head_user_id not in head_ids:
                    head_ids.append(r.head_user_id)
            named_head = len(head_ids)
            for head_id in head_ids:
                head = self.db.query(User).filter(User.id == head_id).first()
                age_groups[age_group_for_dob(head.date_of_birth if head else None, at)]["named"] += 1
            named_members = 0
            seen_members = set()
            for r in rows:
                if r.head_user_id is not None or r.family_member_id is None:
                    continue
                if r.family_member_id in seen_members:
                    continue
                seen_members.add(r.family_member_id)
                m = self.db.query(FamilyMember).filter(FamilyMember.id == r.family_member_id).first()
                # POP-004: a member row linked to a counted head is the
                # head's own person record; the head is counted exactly once.
                if m is not None and m.user_id is not None and m.user_id in head_ids:
                    continue
                named_members += 1
                age_groups[age_group_for_dob(m.date_of_birth if m else None, at)]["named"] += 1
        buckets = (self.db.query(HouseholdDemographicCount)
                   .filter(HouseholdDemographicCount.household_id == hh.id).all())
        aggregate = 0
        for b in buckets:
            if self._covers(b.effective_from, b.effective_to, at):
                aggregate += b.count
                age_groups[b.age_group]["aggregate"] += b.count
        period = self._period_covering(hh.id, at)
        total = named_head + named_members + aggregate
        return {"household_id": hh.id, "named_head": named_head, "named_members": named_members,
                "named_total": named_head + named_members, "aggregate_total": aggregate,
                "total": total, "age_groups": age_groups,
                "location_id": period.location_id if period else None}

    def get_breakdown(self, actor: User, household_id: int, as_of: Optional[datetime] = None) -> Dict[str, Any]:
        hh = self._scoped_household(actor, household_id)
        return self._breakdown_for_household(hh, as_of or datetime.utcnow())

    def population_by_location(self, actor: User, organization_id: Optional[int] = None,
                               as_of: Optional[datetime] = None, location_id: Optional[int] = None) -> List[Dict[str, Any]]:
        self._require_role(actor, *STAFF_ROLES)
        org = self._actor_org(actor, organization_id)
        at = as_of or datetime.utcnow()
        allowed_locs = set(self.descendant_location_ids(location_id)) if location_id else None
        if location_id is not None:
            loc = self.db.query(Location).filter(Location.id == location_id).first()
            if loc is None:
                raise ValueError("location not found")
            if loc.organization_id != org:
                raise PermissionError("location belongs to another organization")
        households = (self.db.query(Household)
                      .filter(Household.organization_id == org, Household.record_status == "active").all())
        grouped: Dict[int, Dict[str, Any]] = {}
        for hh in households:
            bd = self._breakdown_for_household(hh, at)
            lid = bd["location_id"]
            if lid is None:
                continue
            if allowed_locs is not None and lid not in allowed_locs:
                continue
            g = grouped.setdefault(lid, {"location_id": lid, "households": 0,
                                         "named_total": 0, "aggregate_total": 0, "total": 0})
            g["households"] += 1
            g["named_total"] += bd["named_total"]
            g["aggregate_total"] += bd["aggregate_total"]
            g["total"] += bd["total"]
        out = []
        for lid, g in grouped.items():
            loc = self.db.query(Location).filter(Location.id == lid).first()
            g["location_name"] = loc.name if loc else None
            out.append(g)
        return sorted(out, key=lambda x: (x["location_name"] or ""))

    # ---------- transfer & split ----------
    def transfer_member(self, actor: User, member_id: int, to_household_id: int,
                        effective_at: datetime, reason: Optional[str] = "transfer") -> HouseholdMembershipHistory:
        self._require_role(actor, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        effective_at = _to_naive_utc(effective_at)
        member = self.db.query(FamilyMember).filter(FamilyMember.id == member_id).first()
        if member is None:
            raise ValueError("member not found")
        src = self._scoped_household(actor, member.household_id) if member.household_id else None
        if src is None:
            raise ValueError("member has no current household")
        dst = self._scoped_household(actor, to_household_id)
        if dst.organization_id != src.organization_id:
            raise PermissionError("destination household belongs to another organization")
        row = self._open_membership_for_member(member_id)
        if row is None or row.household_id != src.id:
            raise ValueError("member has no open membership in source household")
        if effective_at <= row.effective_from:
            raise ValueError("effective_at must be after membership start")
        try:
            row.effective_to = effective_at
            new_row = HouseholdMembershipHistory(
                organization_id=src.organization_id, household_id=dst.id, family_member_id=member.id,
                effective_from=effective_at, effective_to=None, reason=reason,
                source="transfer", recorded_by=actor.id)
            self.db.add(new_row)
            member.household_id = dst.id
            member.updated_at = datetime.utcnow()
            self._log_audit(actor, "household_member_transferred", "household", dst.id,
                            f"member={member_id} from={src.id} to={dst.id}")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(new_row)
        return new_row

    def request_split(self, actor: User, parent_household_id: int, effective_at: datetime,
                      member_ids: Optional[List[int]] = None,
                      aggregate_allocations: Optional[List[Dict[str, Any]]] = None,
                      proposed_head_user_id: Optional[int] = None,
                      destination_location_id: Optional[int] = None,
                      reason: Optional[str] = None, source: Optional[str] = None,
                      notes: Optional[str] = None) -> HouseholdSplitRequest:
        self._require_role(actor, UserRole.CASE_WORKER, UserRole.SUPERVISOR,
                           UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        parent = self._scoped_household(actor, parent_household_id)
        org = parent.organization_id
        if org is None:
            raise PermissionError("parent household has no organization")
        member_ids = list(dict.fromkeys(member_ids or []))
        for mid in member_ids:
            row = self._open_membership_for_member(mid)
            if row is None or row.household_id != parent.id:
                raise ValueError(f"member {mid} is not an open member of parent household")
        allocations = aggregate_allocations or []
        seen = set()
        for a in allocations:
            self._validate_bucket(a.get("age_group"), a.get("sex"), a.get("count"))
            if int(a["count"]) <= 0:
                raise ValueError("allocation count must be > 0")
            key = (a["age_group"], a["sex"])
            if key in seen:
                raise ValueError(f"duplicate allocation bucket {key}")
            seen.add(key)
            bucket = self._bucket_covering(parent.id, a["age_group"], a["sex"], effective_at)
            if bucket is None or bucket.count < int(a["count"]):
                raise ValueError(f"insufficient aggregate count in parent bucket {key}")
        if proposed_head_user_id is not None:
            u = self.db.query(User).filter(User.id == proposed_head_user_id).first()
            if u is None:
                raise ValueError("proposed head user not found")
            if u.organization_id != org:
                raise PermissionError("proposed head belongs to another organization")
            if u.role != UserRole.BENEFICIARY:
                raise ValueError("proposed head must be a beneficiary user")
        if destination_location_id is not None:
            loc = self.db.query(Location).filter(Location.id == destination_location_id).first()
            if loc is None:
                raise ValueError("destination location not found")
            if loc.organization_id != org:
                raise PermissionError("destination location belongs to another organization")
            if not loc.is_active:
                raise ValueError("destination location is inactive")
        if not member_ids and not allocations and proposed_head_user_id is None:
            raise ValueError("split request must move at least one member, allocation, or head")
        if not member_ids and not allocations:
            raise ValueError("split request must move at least one member or aggregate allocation")
        req = HouseholdSplitRequest(
            organization_id=org, parent_household_id=parent.id, status="pending",
            proposed_head_user_id=proposed_head_user_id,
            destination_location_id=destination_location_id,
            member_ids_json=json.dumps(member_ids),
            aggregate_allocations_json=json.dumps(allocations) if allocations else None,
            effective_at=effective_at, reason=reason, source=source, notes=notes,
            requested_by=actor.id)
        self.db.add(req)
        self.db.flush()
        self._log_audit(actor, "split_requested", "household", parent.id, f"split_request={req.id}")
        self.db.commit()
        self.db.refresh(req)
        return req

    def get_split_request(self, actor: User, request_id: int) -> HouseholdSplitRequest:
        self._require_role(actor, *STAFF_ROLES)
        req = self.db.query(HouseholdSplitRequest).filter(HouseholdSplitRequest.id == request_id).first()
        if req is None:
            raise ValueError("split request not found")
        if actor.role != UserRole.PLATFORM_ADMIN and req.organization_id != actor.organization_id:
            raise PermissionError("split request belongs to another organization")
        return req

    def approve_split(self, actor: User, request_id: int) -> Dict[str, Any]:
        self._require_role(actor, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        req = self.get_split_request(actor, request_id)
        if req.status != "pending":
            raise ValueError(f"split request is {req.status}, not pending")
        if actor.id == req.requested_by:
            raise PermissionError("approver must differ from requester")
        org = req.organization_id
        eff = req.effective_at
        try:
            parent = self.db.query(Household).filter(Household.id == req.parent_household_id).first()
            if parent is None or parent.organization_id != org:
                raise PermissionError("parent household organization mismatch")
            member_ids = json.loads(req.member_ids_json or "[]")
            allocations = json.loads(req.aggregate_allocations_json or "[]")
            # Re-validate members still open in parent at effective date.
            member_rows = []
            for mid in member_ids:
                row = self._open_membership_for_member(mid)
                if row is None or row.household_id != parent.id or not self._covers(row.effective_from, None, eff):
                    raise ValueError(f"member {mid} no longer an open parent member at effective date")
                member_rows.append(row)
            # Re-validate aggregate buckets at effective date.
            bucket_rows = []
            for a in allocations:
                bucket = self._bucket_covering(parent.id, a["age_group"], a["sex"], eff)
                if bucket is None or bucket.count < int(a["count"]):
                    raise ValueError("insufficient aggregate count at approval")
                bucket_rows.append((a, bucket))
            if req.destination_location_id is not None:
                dest_loc_id = req.destination_location_id
                dloc = self.db.query(Location).filter(Location.id == dest_loc_id).first()
                if dloc is None or dloc.organization_id != org or not dloc.is_active:
                    raise ValueError("destination location invalid at approval")
            else:
                period = self._period_covering(parent.id, eff)
                if period is None:
                    raise ValueError("no parent residence at effective date and no destination given")
                dest_loc_id = period.location_id

            child = Household(household_reference=self._new_household_reference(),
                              primary_beneficiary_id=req.proposed_head_user_id,
                              organization_id=org, information_status="not_provided",
                              record_status="active")
            self.db.add(child)
            self.db.flush()

            # Head move: if the proposed head is the parent head, close parent head tenure.
            if req.proposed_head_user_id is not None and parent.primary_beneficiary_id == req.proposed_head_user_id:
                for r in self._memberships_covering(parent.id, eff):
                    if r.head_user_id == req.proposed_head_user_id and r.effective_to is None:
                        r.effective_to = eff
                parent.primary_beneficiary_id = None
                parent.updated_at = datetime.utcnow()
            if req.proposed_head_user_id is not None:
                self.db.add(HouseholdMembershipHistory(
                    organization_id=org, household_id=child.id, head_user_id=req.proposed_head_user_id,
                    effective_from=eff, effective_to=None, reason="split_in",
                    source="split", recorded_by=actor.id))

            for row, mid in zip(member_rows, member_ids):
                row.effective_to = eff
                self.db.add(HouseholdMembershipHistory(
                    organization_id=org, household_id=child.id, family_member_id=mid,
                    effective_from=eff, effective_to=None, reason="split_in",
                    source="split", recorded_by=actor.id))
                member = self.db.query(FamilyMember).filter(FamilyMember.id == mid).first()
                member.household_id = child.id
                member.updated_at = datetime.utcnow()

            for a, bucket in bucket_rows:
                alloc = int(a["count"])
                bucket.effective_to = eff
                if bucket.count - alloc > 0:
                    self.db.add(HouseholdDemographicCount(
                        organization_id=org, household_id=parent.id, age_group=a["age_group"],
                        sex=a["sex"], count=bucket.count - alloc, effective_from=eff,
                        effective_to=None, source="split", recorded_by=actor.id))
                self.db.add(HouseholdDemographicCount(
                    organization_id=org, household_id=child.id, age_group=a["age_group"],
                    sex=a["sex"], count=alloc, effective_from=eff, effective_to=None,
                    source="split", recorded_by=actor.id))

            self.db.add(HouseholdLocationPeriod(
                organization_id=org, household_id=child.id, location_id=dest_loc_id,
                effective_from=eff, effective_to=None, reason="split",
                source="split", recorded_by=actor.id))

            event = HouseholdSplitEvent(
                organization_id=org, parent_household_id=parent.id, child_household_id=child.id,
                split_request_id=req.id, effective_at=eff, reason=req.reason,
                source=req.source, operator_id=actor.id)
            self.db.add(event)
            self.db.flush()
            req.status = "approved"
            req.reviewed_by = actor.id
            req.reviewed_at = datetime.utcnow()
            req.result_child_household_id = child.id
            req.updated_at = datetime.utcnow()
            self._log_audit(actor, "split_approved", "household", child.id,
                            f"split_request={req.id} parent={parent.id} child={child.id}")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(child)
        self.db.refresh(event)
        self.db.refresh(req)
        return {"child": child, "event": event, "request": req}

    def reject_split(self, actor: User, request_id: int, rejection_reason: str) -> HouseholdSplitRequest:
        self._require_role(actor, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        req = self.get_split_request(actor, request_id)
        if req.status != "pending":
            raise ValueError(f"split request is {req.status}, not pending")
        if actor.id == req.requested_by:
            raise PermissionError("reviewer must differ from requester")
        if not rejection_reason:
            raise ValueError("rejection reason is required")
        req.status = "rejected"
        req.reviewed_by = actor.id
        req.reviewed_at = datetime.utcnow()
        req.rejection_reason = rejection_reason
        req.updated_at = datetime.utcnow()
        self._log_audit(actor, "split_rejected", "household", req.parent_household_id,
                        f"split_request={req.id} reason={rejection_reason}")
        self.db.commit()
        self.db.refresh(req)
        return req

    # ---------- campaigns / items / distributions ----------
    def create_campaign(self, actor: User, name: str, code: str, organization_id: Optional[int] = None,
                        location_id: Optional[int] = None, starts_at=None, ends_at=None,
                        description: Optional[str] = None) -> DistributionCampaign:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        starts_at, ends_at = _to_naive_utc(starts_at), _to_naive_utc(ends_at)
        org = self._actor_org(actor, organization_id)
        if not name or not code:
            raise ValueError("campaign name and code are required")
        if starts_at and ends_at and ends_at < starts_at:
            raise ValueError("ends_at must be >= starts_at")
        if location_id is not None:
            loc = self.db.query(Location).filter(Location.id == location_id).first()
            if loc is None:
                raise ValueError("campaign location not found")
            if loc.organization_id != org:
                raise PermissionError("campaign location belongs to another organization")
        if self.db.query(DistributionCampaign).filter(
                DistributionCampaign.organization_id == org, DistributionCampaign.code == code).first():
            raise ValueError("campaign code already exists in organization")
        camp = DistributionCampaign(organization_id=org, name=name, code=code, location_id=location_id,
                                    starts_at=starts_at, ends_at=ends_at, status="draft",
                                    description=description, created_by=actor.id)
        self.db.add(camp)
        self.db.flush()
        self._log_audit(actor, "campaign_created", "distribution_campaign", camp.id, f"code={code} org={org}")
        self.db.commit()
        self.db.refresh(camp)
        return camp

    def _scoped_campaign(self, actor: User, campaign_id: int) -> DistributionCampaign:
        camp = self.db.query(DistributionCampaign).filter(DistributionCampaign.id == campaign_id).first()
        if camp is None:
            raise ValueError("campaign not found")
        if actor.role != UserRole.PLATFORM_ADMIN and camp.organization_id != actor.organization_id:
            raise PermissionError("campaign belongs to another organization")
        return camp

    def activate_campaign(self, actor: User, campaign_id: int) -> DistributionCampaign:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        camp = self._scoped_campaign(actor, campaign_id)
        if camp.status != "draft":
            raise ValueError(f"campaign is {camp.status}, not draft")
        camp.status = "active"
        camp.updated_at = datetime.utcnow()
        self._log_audit(actor, "campaign_activated", "distribution_campaign", camp.id, "active")
        self.db.commit()
        self.db.refresh(camp)
        return camp

    def close_campaign(self, actor: User, campaign_id: int) -> DistributionCampaign:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        camp = self._scoped_campaign(actor, campaign_id)
        if camp.status == "closed":
            raise ValueError("campaign already closed")
        camp.status = "closed"
        camp.updated_at = datetime.utcnow()
        self._log_audit(actor, "campaign_closed", "distribution_campaign", camp.id, "closed")
        self.db.commit()
        self.db.refresh(camp)
        return camp

    def create_item(self, actor: User, campaign_id: int, item_name: str, unit: str,
                    planned_quantity: Optional[int] = None, service_id: Optional[int] = None,
                    notes: Optional[str] = None) -> DistributionItem:
        self._require_role(actor, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        camp = self._scoped_campaign(actor, campaign_id)
        if camp.status == "closed":
            raise ValueError("cannot add items to a closed campaign")
        if not item_name or not unit:
            raise ValueError("item_name and unit are required")
        if planned_quantity is not None and planned_quantity < 0:
            raise ValueError("planned_quantity must be >= 0")
        if service_id is not None:
            from app.models import Service
            svc = self.db.query(Service).filter(Service.id == service_id).first()
            if svc is None:
                raise ValueError("service not found")
            if svc.organization_id != camp.organization_id:
                raise PermissionError("service belongs to another organization")
        item = DistributionItem(organization_id=camp.organization_id, campaign_id=camp.id,
                                service_id=service_id, item_name=item_name, unit=unit,
                                planned_quantity=planned_quantity, notes=notes)
        self.db.add(item)
        self.db.flush()
        self._log_audit(actor, "distribution_item_created", "distribution_campaign", camp.id, f"item={item.id}")
        self.db.commit()
        self.db.refresh(item)
        return item

    def record_distribution(self, actor: User, campaign_id: int, item_id: int, household_id: int,
                            location_id: int, quantity: int, distributed_at: datetime,
                            idempotency_key: str, family_member_id: Optional[int] = None,
                            receipt_reference: Optional[str] = None,
                            assistance_request_id: Optional[int] = None,
                            notes: Optional[str] = None) -> Dict[str, Any]:
        self._require_role(actor, UserRole.CASE_WORKER, UserRole.SUPERVISOR,
                           UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        distributed_at = _to_naive_utc(distributed_at)
        if not idempotency_key:
            raise ValueError("idempotency_key is required")
        if quantity is None or int(quantity) <= 0:
            raise ValueError("quantity must be > 0")
        camp = self._scoped_campaign(actor, campaign_id)
        org = camp.organization_id
        item = self.db.query(DistributionItem).filter(DistributionItem.id == item_id).first()
        if item is None or item.campaign_id != camp.id or item.organization_id != org:
            raise ValueError("item not found in campaign/organization")

        existing = (self.db.query(AidDistribution)
                    .filter(AidDistribution.organization_id == org,
                            AidDistribution.campaign_id == camp.id,
                            AidDistribution.item_id == item.id,
                            AidDistribution.idempotency_key == idempotency_key).first())
        if existing is not None:
            return {"distribution": existing, "replayed": True, "warnings": []}

        if camp.status != "active":
            raise ValueError(f"campaign is {camp.status}, not active")
        if camp.starts_at and distributed_at < camp.starts_at:
            raise ValueError("distributed_at is before campaign start")
        if camp.ends_at and distributed_at > camp.ends_at:
            raise ValueError("distributed_at is after campaign end")

        hh = self.db.query(Household).filter(Household.id == household_id).first()
        if hh is None:
            raise ValueError("household not found")
        if hh.organization_id != org:
            raise PermissionError("household belongs to another organization")

        period = self._period_covering(hh.id, distributed_at)
        if period is None:
            raise ValueError("household has no recorded residence at distribution date")
        if period.location_id != location_id:
            raise ValueError(f"location mismatch: household resided at location {period.location_id} at distribution date")
        loc = self.db.query(Location).filter(Location.id == location_id).first()
        if loc is None or loc.organization_id != org:
            raise PermissionError("distribution location belongs to another organization")

        if family_member_id is not None:
            member = self.db.query(FamilyMember).filter(FamilyMember.id == family_member_id).first()
            if member is None:
                raise ValueError("family member not found")
            rows = (self.db.query(HouseholdMembershipHistory)
                    .filter(HouseholdMembershipHistory.family_member_id == member.id).all())
            ok = any(r.household_id == hh.id and self._covers(r.effective_from, r.effective_to, distributed_at) for r in rows)
            if not ok:
                raise ValueError("member was not in this household at distribution date")

        if assistance_request_id is not None:
            req = self.db.query(AssistanceRequest).filter(AssistanceRequest.id == assistance_request_id).first()
            if req is None or req.organization_id != org:
                raise ValueError("assistance request not found in organization")

        if receipt_reference:
            dup = (self.db.query(AidDistribution)
                   .filter(AidDistribution.organization_id == org,
                           AidDistribution.receipt_reference == receipt_reference).first())
            if dup is not None:
                raise ValueError("receipt_reference already used in organization")

        priors = (self.db.query(AidDistribution)
                  .filter(AidDistribution.organization_id == org, AidDistribution.campaign_id == camp.id,
                          AidDistribution.item_id == item.id, AidDistribution.household_id == hh.id,
                          AidDistribution.status == "recorded").all())
        warnings = []
        if priors:
            warnings.append(f"possible duplicate: household already received item {item.id} in campaign "
                            f"{camp.id} ({len(priors)} prior recorded distribution(s), latest id={max(p.id for p in priors)}); "
                            "verify this is a legitimate additional round")

        dist = AidDistribution(
            organization_id=org, campaign_id=camp.id, item_id=item.id, household_id=hh.id,
            family_member_id=family_member_id, assistance_request_id=assistance_request_id,
            location_id=period.location_id, location_name_snapshot=loc.name,
            location_period_id=period.id, quantity=int(quantity), distributed_at=distributed_at,
            distributed_by=actor.id, receipt_reference=receipt_reference,
            idempotency_key=idempotency_key, status="recorded", notes=notes)
        try:
            self.db.add(dist)
            self.db.flush()
            self._log_audit(actor, "distribution_recorded", "aid_distribution", dist.id,
                            f"campaign={camp.id} item={item.id} household={hh.id} qty={quantity}")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raced = (self.db.query(AidDistribution)
                     .filter(AidDistribution.organization_id == org, AidDistribution.campaign_id == camp.id,
                             AidDistribution.item_id == item.id,
                             AidDistribution.idempotency_key == idempotency_key).first())
            if raced is not None:
                return {"distribution": raced, "replayed": True, "warnings": warnings}
            raise
        self.db.refresh(dist)
        return {"distribution": dist, "replayed": False, "warnings": warnings}

    def void_distribution(self, actor: User, distribution_id: int, void_reason: str) -> AidDistribution:
        self._require_role(actor, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN)
        dist = self.db.query(AidDistribution).filter(AidDistribution.id == distribution_id).first()
        if dist is None:
            raise ValueError("distribution not found")
        if actor.role != UserRole.PLATFORM_ADMIN and dist.organization_id != actor.organization_id:
            raise PermissionError("distribution belongs to another organization")
        if dist.status == "voided":
            raise ValueError("distribution already voided")
        if not void_reason:
            raise ValueError("void reason is required")
        dist.status = "voided"
        dist.void_reason = void_reason
        dist.voided_by = actor.id
        self._log_audit(actor, "distribution_voided", "aid_distribution", dist.id, void_reason)
        self.db.commit()
        self.db.refresh(dist)
        return dist

    def get_campaign(self, actor: User, campaign_id: int) -> DistributionCampaign:
        self._require_role(actor, *STAFF_ROLES)
        return self._scoped_campaign(actor, campaign_id)

    def list_campaigns(self, actor: User, organization_id: Optional[int] = None,
                       status: Optional[str] = None) -> List[DistributionCampaign]:
        self._require_role(actor, *STAFF_ROLES)
        org = self._actor_org(actor, organization_id)
        q = self.db.query(DistributionCampaign).filter(DistributionCampaign.organization_id == org)
        if status:
            q = q.filter(DistributionCampaign.status == status)
        return q.order_by(DistributionCampaign.id.asc()).all()

    def list_items(self, actor: User, campaign_id: int) -> List[DistributionItem]:
        camp = self.get_campaign(actor, campaign_id)
        return (self.db.query(DistributionItem)
                .filter(DistributionItem.campaign_id == camp.id).order_by(DistributionItem.id.asc()).all())

    def get_distribution(self, actor: User, distribution_id: int) -> AidDistribution:
        dist = self.db.query(AidDistribution).filter(AidDistribution.id == distribution_id).first()
        if dist is None:
            raise ValueError("distribution not found")
        if actor.role == UserRole.PLATFORM_ADMIN:
            return dist
        if actor.role == UserRole.BENEFICIARY:
            hh = self.db.query(Household).filter(Household.id == dist.household_id).first()
            if hh is not None and hh.primary_beneficiary_id == actor.id:
                return dist
            raise PermissionError("distribution not accessible to this beneficiary")
        if actor.organization_id is None or dist.organization_id != actor.organization_id:
            raise PermissionError("distribution belongs to another organization")
        return dist

    def list_distributions(self, actor: User, organization_id: Optional[int] = None,
                           campaign_id: Optional[int] = None, household_id: Optional[int] = None,
                           status: Optional[str] = None) -> List[AidDistribution]:
        self._require_role(actor, *STAFF_ROLES)
        org = self._actor_org(actor, organization_id)
        q = self.db.query(AidDistribution).filter(AidDistribution.organization_id == org)
        if campaign_id is not None:
            q = q.filter(AidDistribution.campaign_id == campaign_id)
        if household_id is not None:
            q = q.filter(AidDistribution.household_id == household_id)
        if status:
            q = q.filter(AidDistribution.status == status)
        return q.order_by(AidDistribution.distributed_at.asc()).all()

    def get_demographic_counts(self, actor: User, household_id: int,
                               as_of: Optional[datetime] = None) -> List[HouseholdDemographicCount]:
        hh = self._scoped_household(actor, household_id)
        at = as_of or datetime.utcnow()
        rows = (self.db.query(HouseholdDemographicCount)
                .filter(HouseholdDemographicCount.household_id == hh.id).all())
        return [r for r in rows if self._covers(r.effective_from, r.effective_to, at)]

    def distribution_coverage(self, actor: User, campaign_id: int) -> Dict[str, Any]:
        """Denominator (v1 definition): households in the campaign org whose
        residence period covers the campaign start (or distributed-now if the
        campaign has no start), restricted to the campaign location subtree
        when the campaign has a location. Received = distinct households with
        a recorded (non-voided) distribution in this campaign."""
        self._require_role(actor, *STAFF_ROLES)
        camp = self._scoped_campaign(actor, campaign_id)
        at = camp.starts_at or datetime.utcnow()
        allowed = set(self.descendant_location_ids(camp.location_id)) if camp.location_id else None
        denom = []
        households = (self.db.query(Household)
                      .filter(Household.organization_id == camp.organization_id,
                              Household.record_status == "active").all())
        for hh in households:
            period = self._period_covering(hh.id, at)
            if period is None:
                continue
            if allowed is not None and period.location_id not in allowed:
                continue
            denom.append(hh.id)
        received = sorted({d.household_id for d in self.db.query(AidDistribution).filter(
            AidDistribution.campaign_id == camp.id, AidDistribution.status == "recorded").all()})
        not_received = sorted(set(denom) - set(received))
        return {"campaign_id": camp.id, "denominator_count": len(denom),
                "received_count": len(received), "not_received_count": len(not_received),
                "denominator_household_ids": sorted(denom), "received_household_ids": received,
                "not_received_household_ids": not_received}
