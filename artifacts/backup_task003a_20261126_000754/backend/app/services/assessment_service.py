from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models import (
    NeedsAssessment, NeedRecord, AssessmentHistory, User, UserRole,
    Household, AssistanceRequest, Service, ServiceRequirement, AuditEvent,
)
from app.schemas import (
    NeedsAssessmentCreate, NeedsAssessmentUpdate, ReviewerFindings,
)

VALID_TRANSITIONS = {
    "draft": ["in_review"],
    "in_review": ["completed", "needs_more_information"],
    "needs_more_information": ["in_review"],
    "completed": ["superseded"],
    "superseded": [],
}


class AssessmentService:
    def __init__(self, db: Session):
        self.db = db

    def _log_audit(self, user: User, action: str, resource_id: int, details: str):
        self.db.add(AuditEvent(
            user_id=user.id, action=action, resource_type="needs_assessment",
            resource_id=resource_id, details=details, success=True,
        ))

    def _can_access(self, a: NeedsAssessment, user: User) -> bool:
        if user.role == UserRole.PLATFORM_ADMIN:
            return True
        if user.role == UserRole.BENEFICIARY:
            return False
        return a.organization_id == user.organization_id

    def _can_edit(self, a: NeedsAssessment, user: User) -> bool:
        if user.role == UserRole.PLATFORM_ADMIN:
            return True
        if a.organization_id != user.organization_id:
            return False
        if user.role in (UserRole.SUPERVISOR, UserRole.ORG_ADMIN):
            return True
        if user.role == UserRole.CASE_WORKER:
            return a.author_id == user.id
        return False

    def _can_review(self, a: NeedsAssessment, user: User) -> bool:
        if user.role == UserRole.PLATFORM_ADMIN:
            return True
        if a.organization_id != user.organization_id:
            return False
        return user.role in (UserRole.SUPERVISOR, UserRole.ORG_ADMIN)

    def _add_history(self, a: NeedsAssessment, prev: Optional[str], new: str, user_id: int, reason: Optional[str]):
        self.db.add(AssessmentHistory(
            assessment_id=a.id, previous_status=prev, new_status=new,
            changed_by=user_id, reason=reason,
        ))

    def create(self, data: NeedsAssessmentCreate, user: User) -> NeedsAssessment:
        if user.role not in (UserRole.CASE_WORKER, UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN):
            raise PermissionError("Not authorized")
        if user.role != UserRole.PLATFORM_ADMIN and data.organization_id != user.organization_id:
            raise PermissionError("Cannot create assessment for another organization")
        if data.household_id:
            hh = self.db.query(Household).filter(Household.id == data.household_id).first()
            if not hh or hh.organization_id != data.organization_id:
                raise ValueError("Invalid household for organization")
        if data.request_id:
            rq = self.db.query(AssistanceRequest).filter(AssistanceRequest.id == data.request_id).first()
            if not rq or rq.organization_id != data.organization_id:
                raise ValueError("Invalid request for organization")

        a = NeedsAssessment(
            household_id=data.household_id,
            request_id=data.request_id,
            organization_id=data.organization_id,
            author_id=user.id,
            status="draft",
            revision=1,
            information_sources=data.information_sources,
            missing_information=data.missing_information,
        )
        self.db.add(a)
        self.db.flush()
        for n in data.needs:
            self.db.add(NeedRecord(assessment_id=a.id, **n.model_dump()))
        self._add_history(a, None, "draft", user.id, "Assessment created")
        self._log_audit(user, "assessment_created", a.id, f"Created assessment {a.id}")
        self.db.commit()
        self.db.refresh(a)
        return a

    def get(self, assessment_id: int, user: User) -> Optional[NeedsAssessment]:
        a = self.db.query(NeedsAssessment).filter(NeedsAssessment.id == assessment_id).first()
        if not a or not self._can_access(a, user):
            return None
        return a

    def list(self, user: User, household_id: Optional[int] = None, request_id: Optional[int] = None) -> List[NeedsAssessment]:
        query = self.db.query(NeedsAssessment)
        if user.role == UserRole.BENEFICIARY:
            return []
        if user.role != UserRole.PLATFORM_ADMIN:
            query = query.filter(NeedsAssessment.organization_id == user.organization_id)
        if household_id:
            query = query.filter(NeedsAssessment.household_id == household_id)
        if request_id:
            query = query.filter(NeedsAssessment.request_id == request_id)
        return query.order_by(NeedsAssessment.created_at.desc()).all()

    def update(self, assessment_id: int, data: NeedsAssessmentUpdate, user: User) -> Optional[NeedsAssessment]:
        a = self.get(assessment_id, user)
        if not a:
            return None
        if not self._can_edit(a, user):
            raise PermissionError("Insufficient permissions")
        if a.status != "draft":
            raise ValueError("Only draft assessments can be edited")
        for field in ("household_id", "request_id", "information_sources", "missing_information"):
            val = getattr(data, field)
            if val is not None:
                setattr(a, field, val)
        if data.needs is not None:
            for n in list(a.needs):
                self.db.delete(n)
            self.db.flush()
            for n in data.needs:
                self.db.add(NeedRecord(assessment_id=a.id, **n.model_dump()))
        a.updated_at = datetime.utcnow()
        self._log_audit(user, "assessment_updated", a.id, f"Updated assessment {a.id}")
        self.db.commit()
        self.db.refresh(a)
        return a

    def submit(self, assessment_id: int, user: User) -> Optional[NeedsAssessment]:
        a = self.get(assessment_id, user)
        if not a:
            return None
        if not self._can_edit(a, user):
            raise PermissionError("Insufficient permissions")
        if a.status != "draft":
            raise ValueError("Only draft assessments can be submitted")
        prev = a.status
        a.status = "in_review"
        a.updated_at = datetime.utcnow()
        self._add_history(a, prev, "in_review", user.id, "Submitted for review")
        self._log_audit(user, "assessment_submitted", a.id, f"Submitted assessment {a.id}")
        self.db.commit()
        self.db.refresh(a)
        return a

    def review(self, assessment_id: int, findings: ReviewerFindings, user: User) -> Optional[NeedsAssessment]:
        a = self.get(assessment_id, user)
        if not a:
            return None
        if not self._can_review(a, user):
            raise PermissionError("Insufficient permissions")
        if findings.outcome not in ("completed", "needs_more_information"):
            raise ValueError("Invalid review outcome")
        if a.status != "in_review":
            raise ValueError("Only assessments in review can be reviewed")
        prev = a.status
        a.status = findings.outcome
        a.reviewer_comments = findings.reviewer_comments
        a.updated_at = datetime.utcnow()
        self._add_history(a, prev, findings.outcome, user.id, findings.reviewer_comments)
        self._log_audit(user, "assessment_reviewed", a.id, f"Assessment {a.id} -> {findings.outcome}")
        self.db.commit()
        self.db.refresh(a)
        return a

    def revise(self, assessment_id: int, user: User) -> Optional[NeedsAssessment]:
        a = self.get(assessment_id, user)
        if not a:
            return None
        if not self._can_edit(a, user):
            raise PermissionError("Insufficient permissions")
        new = NeedsAssessment(
            household_id=a.household_id,
            request_id=a.request_id,
            organization_id=a.organization_id,
            author_id=user.id,
            status="draft",
            revision=a.revision + 1,
            revision_of_id=a.id,
            information_sources=a.information_sources,
            missing_information=a.missing_information,
        )
        self.db.add(new)
        self.db.flush()
        for n in a.needs:
            self.db.add(NeedRecord(
                assessment_id=new.id, category=n.category, description=n.description,
                reported_need=n.reported_need, source=n.source, date_reported=n.date_reported,
                member_id=n.member_id, explanation=n.explanation, status=n.status,
                reviewer_observations=n.reviewer_observations, missing_info=n.missing_info,
            ))
        if a.status != "superseded":
            prev = a.status
            a.status = "superseded"
            a.updated_at = datetime.utcnow()
            self._add_history(a, prev, "superseded", user.id, f"Superseded by revision {new.revision}")
        self._add_history(new, None, "draft", user.id, f"Revision {new.revision} of assessment {a.id}")
        self._log_audit(user, "assessment_revised", new.id, f"Created revision {new.revision} of {a.id}")
        self.db.commit()
        self.db.refresh(new)
        return new

    def service_matches(self, assessment_id: int, user: User) -> Optional[List[dict]]:
        a = self.get(assessment_id, user)
        if not a:
            return None
        categories = {n.category for n in a.needs if n.category}
        services = self.db.query(Service).filter(
            Service.organization_id == a.organization_id,
            Service.status == "published",
            Service.is_active == True,
        ).all()
        matches = []
        for s in services:
            if s.category not in categories:
                continue
            reqs = self.db.query(ServiceRequirement).filter(
                ServiceRequirement.service_id == s.id, ServiceRequirement.is_active == True
            ).all()
            matches.append({
                "service_id": s.id,
                "name": s.name,
                "category": s.category,
                "availability": s.availability,
                "status": s.status,
                "coverage_area": s.coverage_area,
                "reason": f"Category '{s.category}' matches a reported need",
                "unmet_requirements": [r.title for r in reqs],
            })
        return matches