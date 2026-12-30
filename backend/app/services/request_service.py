from datetime import datetime
import time
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from app.models import (
    AssistanceRequest, Service, RequestStatus, RequestStatusHistory,
    CaseNote, CaseAssignmentHistory, AdditionalInfoRequest, User, UserRole, Organization,
    AuditEvent, Notification
)
from app.schemas import (
    AssistanceRequestCreate, AssistanceRequestUpdate, AssistanceRequestStatusUpdate,
    AssistanceRequestAssign, CaseNoteCreate, CaseNoteUpdate,
    AdditionalInfoRequestCreate, AdditionalInfoRequestSubmit
)
from app.core.config import settings


class AssistanceRequestService:
    def __init__(self, db: Session):
        self.db = db

    def generate_request_number(self) -> str:
        from datetime import datetime
        import random
        year = datetime.utcnow().year
        count = self.db.query(AssistanceRequest).count() + 1
        return f"REQ-{year}-{count:06d}"

    def create_request(self, request_data: AssistanceRequestCreate, beneficiary: User) -> AssistanceRequest:
        # Idempotency: check if a request with the same key already exists
        if request_data.idempotency_key:
            existing = self.db.query(AssistanceRequest).filter(
                AssistanceRequest.beneficiary_id == beneficiary.id,
                AssistanceRequest.idempotency_key == request_data.idempotency_key
            ).first()
            if existing:
                return existing

        service = self.db.query(Service).filter(Service.id == request_data.service_id).first()
        if not service:
            raise ValueError("Service not found")
        if not service.is_active:
            raise ValueError("Service is not active")
        if service.organization_id != beneficiary.organization_id:
            raise ValueError("Service not available for your organization")

        # LAN-004: generate_request_number is count-based, so concurrent
        # creators can pick the same number and collide on the UNIQUE
        # constraint at commit. Retry ONLY that specific collision with a
        # rollback and a freshly generated number in a new transaction
        # (bounded at 10 attempts). Any other IntegrityError propagates.
        request_number = None
        request = None
        for attempt in range(10):
            request_number = self.generate_request_number()
            request = AssistanceRequest(
                request_number=request_number,
                beneficiary_id=beneficiary.id,
                service_id=request_data.service_id,
                organization_id=beneficiary.organization_id,
                status=RequestStatus.DRAFT,
                need_description=request_data.need_description,
                need_description_en=request_data.need_description_en,
                additional_info=request_data.additional_info,
                idempotency_key=request_data.idempotency_key,
            )
            self.db.add(request)
            try:
                self.db.commit()
                break
            except IntegrityError as e:
                self.db.rollback()
                # Idempotency replay takes precedence (existing behavior).
                if request_data.idempotency_key:
                    existing = self.db.query(AssistanceRequest).filter(
                        AssistanceRequest.beneficiary_id == beneficiary.id,
                        AssistanceRequest.idempotency_key == request_data.idempotency_key
                    ).first()
                    if existing:
                        return existing
                _orig_msg = str(getattr(e, "orig", e))
                _is_number_collision = (
                    "assistance_requests.request_number" in _orig_msg
                    and "unique" in _orig_msg.lower()
                )
                if _is_number_collision and attempt < 9:
                    time.sleep(min(0.05 * (attempt + 1), 0.5))
                    continue
                raise
            except Exception:
                self.db.rollback()
                raise
        self.db.refresh(request)
        
        self._log_audit(beneficiary, "request_created", "assistance_request", request.id, f"Created draft request {request_number}")
        self._create_notification(beneficiary.id, "Request Created", f"Your request {request_number} has been created as draft.")
        return request

    def get_request(self, request_id: int, user: User) -> Optional[AssistanceRequest]:
        request = (
            self.db.query(AssistanceRequest)
            .options(
                joinedload(AssistanceRequest.service),
                joinedload(AssistanceRequest.beneficiary),
                joinedload(AssistanceRequest.assigned_worker),
            )
            .filter(AssistanceRequest.id == request_id)
            .first()
        )
        if not request:
            return None
        if not self._can_access_request(request, user):
            return None
        # Prevent non-beneficiary users from accessing draft requests
        if request.status == RequestStatus.DRAFT and user.role != UserRole.BENEFICIARY:
            return None
        return request

    def list_requests(
        self,
        user: User,
        status: Optional[RequestStatus] = None,
        priority: Optional[int] = None,
        assigned_to_me: bool = False,
        unassigned: bool = False,
        assigned_worker_id: Optional[int] = None,
        search: Optional[str] = None,
        service_id: Optional[int] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Tuple[List[AssistanceRequest], int]:
        query = (
            self.db.query(AssistanceRequest)
            .options(
                joinedload(AssistanceRequest.service),
                joinedload(AssistanceRequest.beneficiary),
                joinedload(AssistanceRequest.assigned_worker),
            )
        )
        if user.role == UserRole.BENEFICIARY:
            query = query.filter(AssistanceRequest.beneficiary_id == user.id)
        elif user.role == UserRole.CASE_WORKER:
            query = query.filter(
                or_(
                    AssistanceRequest.assigned_worker_id == user.id,
                    AssistanceRequest.organization_id == user.organization_id
                )
            )
            # Exclude drafts from case worker view
            query = query.filter(AssistanceRequest.status != RequestStatus.DRAFT)
        elif user.role in [UserRole.SUPERVISOR, UserRole.ORG_ADMIN]:
            query = query.filter(AssistanceRequest.organization_id == user.organization_id)
            # Exclude drafts from supervisor/org admin view
            query = query.filter(AssistanceRequest.status != RequestStatus.DRAFT)
        elif user.role == UserRole.PLATFORM_ADMIN:
            # Platform admin does not auto-access private case content
            query = query.filter(False)
        else:
            query = query.filter(False)

        if status:
            query = query.filter(AssistanceRequest.status == status)
        if priority is not None:
            query = query.filter(AssistanceRequest.priority == priority)
        if assigned_to_me:
            query = query.filter(AssistanceRequest.assigned_worker_id == user.id)
        if unassigned:
            query = query.filter(AssistanceRequest.assigned_worker_id.is_(None))
        if assigned_worker_id is not None:
            query = query.filter(AssistanceRequest.assigned_worker_id == assigned_worker_id)
        if search:
            like = f"%{search}%"
            query = query.filter(
                or_(
                    AssistanceRequest.request_number.ilike(like),
                    AssistanceRequest.need_description.ilike(like),
                )
            )
        if service_id is not None:
            query = query.filter(AssistanceRequest.service_id == service_id)
        if date_from:
            try:
                from datetime import datetime as _dt
                df = _dt.fromisoformat(date_from)
                query = query.filter(AssistanceRequest.created_at >= df)
            except ValueError:
                pass
        if date_to:
            try:
                from datetime import datetime as _dt, timedelta
                dt = _dt.fromisoformat(date_to) + timedelta(days=1)
                query = query.filter(AssistanceRequest.created_at < dt)
            except ValueError:
                pass
        total = query.count()
        requests = query.order_by(AssistanceRequest.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return requests, total

    def _get_base_query(self, user: User):
        query = (
            self.db.query(AssistanceRequest)
            .options(
                joinedload(AssistanceRequest.service),
                joinedload(AssistanceRequest.beneficiary),
                joinedload(AssistanceRequest.assigned_worker),
            )
        )
        if user.role == UserRole.BENEFICIARY:
            query = query.filter(AssistanceRequest.beneficiary_id == user.id)
        elif user.role == UserRole.CASE_WORKER:
            query = query.filter(
                or_(
                    AssistanceRequest.assigned_worker_id == user.id,
                    AssistanceRequest.organization_id == user.organization_id
                )
            )
            # Exclude drafts from case worker view
            query = query.filter(AssistanceRequest.status != RequestStatus.DRAFT)
        elif user.role in [UserRole.SUPERVISOR, UserRole.ORG_ADMIN]:
            query = query.filter(AssistanceRequest.organization_id == user.organization_id)
            # Exclude drafts from supervisor/org admin view
            query = query.filter(AssistanceRequest.status != RequestStatus.DRAFT)
        elif user.role == UserRole.PLATFORM_ADMIN:
            # Platform admin does not auto-access private case content
            query = query.filter(False)
        else:
            query = query.filter(False)
        return query

    def _can_access_request(self, request: AssistanceRequest, user: User) -> bool:
        if user.role == UserRole.PLATFORM_ADMIN:
            # Platform admin does not automatically access private case content
            return False
        if user.role == UserRole.BENEFICIARY:
            return request.beneficiary_id == user.id
        # Non-beneficiary users cannot access draft requests
        if request.status == RequestStatus.DRAFT:
            return False
        if user.role == UserRole.CASE_WORKER:
            return request.assigned_worker_id == user.id
        if user.role in [UserRole.SUPERVISOR, UserRole.ORG_ADMIN]:
            return request.organization_id == user.organization_id
        return False

    def update_request(self, request_id: int, request_data: AssistanceRequestUpdate, user: User) -> Optional[AssistanceRequest]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        if request.status != RequestStatus.DRAFT:
            raise ValueError("Can only update draft requests")
        
        update_data = request_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(request, field, value)
        request.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(request)
        
        self._log_audit(user, "request_updated", "assistance_request", request.id, f"Updated request {request.request_number}")
        return request

    def submit_request(self, request_id: int, user: User) -> Optional[AssistanceRequest]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        if request.status != RequestStatus.DRAFT:
            raise ValueError("Only draft requests can be submitted")
        if not request.need_description or not request.need_description.strip():
            raise ValueError("Need description is required")
        
        old_status = request.status
        request.status = RequestStatus.SUBMITTED
        request.submitted_at = datetime.utcnow()
        request.updated_at = datetime.utcnow()
        
        self._add_status_history(request, old_status, RequestStatus.SUBMITTED, user.id, "Request submitted by beneficiary")
        self.db.commit()
        self.db.refresh(request)
        
        self._log_audit(user, "request_submitted", "assistance_request", request.id, f"Submitted request {request.request_number}")
        self._create_notification(request.beneficiary_id, "Request Submitted", f"Your request {request.request_number} has been submitted.")
        return request

    def update_status(self, request_id: int, status_update: AssistanceRequestStatusUpdate, user: User) -> Optional[AssistanceRequest]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        
        if not self._can_transition_status(request, user, status_update.status):
            raise ValueError("Invalid status transition or insufficient permissions")
        
        old_status = request.status
        request.status = status_update.status
        request.updated_at = datetime.utcnow()
        
        if status_update.status == RequestStatus.UNDER_VERIFICATION:
            request.reviewed_at = datetime.utcnow()
        elif status_update.status == RequestStatus.CLOSED:
            request.closed_at = datetime.utcnow()
        
        reason = status_update.reason or f"Status changed from {old_status.value} to {status_update.status.value}"
        self._add_status_history(request, old_status, status_update.status, user.id, reason)
        self.db.commit()
        self.db.refresh(request)
        
        self._log_audit(user, "request_status_changed", "assistance_request", request.id, reason)
        self._create_notification(
            request.beneficiary_id,
            "Request Status Updated",
            f"Your request {request.request_number} status changed to {status_update.status.value}."
        )
        return request

    def _can_transition_status(self, request: AssistanceRequest, user: User, new_status: RequestStatus) -> bool:
        if user.role == UserRole.BENEFICIARY:
            return False
        if user.role == UserRole.CASE_WORKER:
            if request.assigned_worker_id != user.id and request.organization_id != user.organization_id:
                return False
        elif user.role in [UserRole.SUPERVISOR, UserRole.ORG_ADMIN]:
            if request.organization_id != user.organization_id:
                return False
        elif user.role != UserRole.PLATFORM_ADMIN:
            return False
        
        valid_transitions = {
            RequestStatus.DRAFT: [RequestStatus.SUBMITTED, RequestStatus.CANCELLED],
            RequestStatus.SUBMITTED: [RequestStatus.UNDER_VERIFICATION, RequestStatus.CANCELLED],
            RequestStatus.UNDER_VERIFICATION: [
                RequestStatus.ADDITIONAL_INFO_REQUIRED, RequestStatus.UNDER_HUMAN_REVIEW,
                RequestStatus.CANCELLED
            ],
            RequestStatus.ADDITIONAL_INFO_REQUIRED: [RequestStatus.UNDER_VERIFICATION, RequestStatus.CANCELLED],
            RequestStatus.UNDER_HUMAN_REVIEW: [
                RequestStatus.IN_FOLLOW_UP, RequestStatus.CLOSED, RequestStatus.CANCELLED
            ],
            RequestStatus.IN_FOLLOW_UP: [RequestStatus.CLOSED, RequestStatus.CANCELLED],
            RequestStatus.CLOSED: [],
            RequestStatus.CANCELLED: [],
        }
        return new_status in valid_transitions.get(request.status, [])

    def assign_worker(self, request_id: int, assign_data: AssistanceRequestAssign, user: User) -> Optional[AssistanceRequest]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        if user.role not in [UserRole.SUPERVISOR, UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN]:
            raise ValueError("Insufficient permissions to assign workers")
        
        worker = self.db.query(User).filter(
            User.id == assign_data.assigned_worker_id,
            User.role == UserRole.CASE_WORKER,
            User.organization_id == request.organization_id
        ).first()
        if not worker:
            raise ValueError("Invalid worker")
        
        request.assigned_worker_id = worker.id
        request.updated_at = datetime.utcnow()
        self.db.add(CaseAssignmentHistory(
            request_id=request.id,
            assigned_worker_id=worker.id,
            assigned_by=user.id,
            reason=assign_data.reason,
        ))
        self.db.commit()
        self.db.refresh(request)
        
        self._log_audit(user, "request_assigned", "assistance_request", request.id, f"Assigned request {request.request_number} to worker {worker.full_name}")
        self._create_notification(worker.id, "Request Assigned", f"Request {request.request_number} has been assigned to you.")
        return request

    def add_case_note(self, request_id: int, note_data: CaseNoteCreate, user: User) -> Optional[CaseNote]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        if not self._can_add_note(request, user):
            raise ValueError("Insufficient permissions")
        
        note = CaseNote(
            request_id=request.id,
            author_id=user.id,
            content=note_data.content,
            is_internal=note_data.is_internal,
        )
        self.db.add(note)
        self.db.commit()
        self.db.refresh(note)
        
        self._log_audit(user, "case_note_added", "assistance_request", request.id, f"Added note to request {request.request_number}")
        if not note.is_internal:
            self._create_notification(request.beneficiary_id, "New Note on Request", f"A new note was added to request {request.request_number}.")
        return note

    def _can_add_note(self, request: AssistanceRequest, user: User) -> bool:
        if user.role == UserRole.BENEFICIARY:
            return False
        if user.role == UserRole.CASE_WORKER:
            return request.assigned_worker_id == user.id
        if user.role in [UserRole.SUPERVISOR, UserRole.ORG_ADMIN]:
            return request.organization_id == user.organization_id
        if user.role == UserRole.PLATFORM_ADMIN:
            return False
        return False

    def edit_case_note(self, note_id: int, note_data: CaseNoteUpdate, user: User) -> Optional[CaseNote]:
        note = self.db.query(CaseNote).filter(CaseNote.id == note_id).first()
        if not note:
            return None
        request = self.get_request(note.request_id, user)
        if not request:
            return None
        if not self._can_add_note(request, user):
            raise ValueError("Insufficient permissions")
        if user.role == UserRole.CASE_WORKER and note.author_id != user.id:
            raise ValueError("Only the author can edit this note")
        if note_data.content is not None:
            note.content = note_data.content
        if note_data.is_internal is not None:
            note.is_internal = note_data.is_internal
        note.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(note)
        self._log_audit(user, "case_note_edited", "assistance_request", request.id, f"Edited note {note.id} on request {request.request_number}")
        return note

    def get_case_timeline(self, request_id: int, user: User) -> Optional[List[dict]]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        is_staff = user.role != UserRole.BENEFICIARY
        events: List[dict] = []

        events.append({
            "type": "created",
            "at": request.created_at,
            "actor_id": request.beneficiary_id,
            "title": "Request created",
            "detail": request.request_number,
            "is_internal": False,
        })

        if is_staff:
            for h in request.assignment_history:
                worker_name = h.assigned_worker.full_name if h.assigned_worker else None
                events.append({
                    "type": "assignment",
                    "at": h.created_at,
                    "actor_id": h.assigned_by,
                    "title": "Case assigned",
                    "detail": (f"Assigned to {worker_name}" if worker_name else "Assignment updated") + (f" — {h.reason}" if h.reason else ""),
                    "is_internal": True,
                })

        for h in request.status_history:
            events.append({
                "type": "status",
                "at": h.created_at,
                "actor_id": h.changed_by,
                "title": "Status changed",
                "detail": f"{h.previous_status.value if h.previous_status else '-'} → {h.new_status.value}" + (f" — {h.reason}" if h.reason else ""),
                "is_internal": False,
            })

        for n in request.case_notes:
            if n.is_internal and not is_staff:
                continue
            events.append({
                "type": "note",
                "at": n.created_at,
                "actor_id": n.author_id,
                "title": "Internal note" if n.is_internal else "Note",
                "detail": n.content,
                "is_internal": n.is_internal,
            })

        for i in request.additional_info_requests:
            events.append({
                "type": "additional_info",
                "at": i.created_at,
                "actor_id": i.requested_by,
                "title": "Additional information requested",
                "detail": f"{i.field_name}: {i.description}",
                "is_internal": False,
            })

        if is_staff:
            for a in request.audit_events:
                events.append({
                    "type": "audit",
                    "at": a.created_at,
                    "actor_id": a.user_id,
                    "title": a.action,
                    "detail": a.details,
                    "is_internal": True,
                })

        events.sort(key=lambda e: e["at"] or datetime.min)
        return events

    def request_additional_info(self, request_id: int, info_data: AdditionalInfoRequestCreate, user: User) -> Optional[AdditionalInfoRequest]:
        request = self.get_request(request_id, user)
        if not request:
            return None
        if not self._can_add_note(request, user):
            raise ValueError("Insufficient permissions")
        if request.status != RequestStatus.ADDITIONAL_INFO_REQUIRED and request.status != RequestStatus.UNDER_VERIFICATION:
            raise ValueError("Request must be in verification or additional info required status")
        
        info_request = AdditionalInfoRequest(
            request_id=request.id,
            requested_by=user.id,
            field_name=info_data.field_name,
            description=info_data.description,
            description_en=info_data.description_en,
        )
        self.db.add(info_request)
        
        if request.status != RequestStatus.ADDITIONAL_INFO_REQUIRED:
            old_status = request.status
            request.status = RequestStatus.ADDITIONAL_INFO_REQUIRED
            request.updated_at = datetime.utcnow()
            self._add_status_history(request, old_status, RequestStatus.ADDITIONAL_INFO_REQUIRED, user.id, "Additional information requested")
        
        self.db.commit()
        self.db.refresh(info_request)
        
        self._log_audit(user, "additional_info_requested", "assistance_request", request.id, f"Requested additional info for {request.request_number}: {info_data.field_name}")
        self._create_notification(request.beneficiary_id, "Additional Information Required", f"Request {request.request_number} requires additional information: {info_data.field_name}")
        return info_request

    def submit_additional_info(self, info_request_id: int, submit_data: AdditionalInfoRequestSubmit, user: User) -> Optional[AdditionalInfoRequest]:
        info_request = self.db.query(AdditionalInfoRequest).filter(AdditionalInfoRequest.id == info_request_id).first()
        if not info_request:
            return None
        request = self.get_request(info_request.request_id, user)
        if not request:
            return None
        if request.beneficiary_id != user.id:
            raise ValueError("Only the beneficiary can submit additional information")
        if info_request.is_satisfied:
            raise ValueError("Information already submitted")
        
        info_request.is_satisfied = True
        info_request.response = submit_data.response
        info_request.responded_at = datetime.utcnow()
        info_request.updated_at = datetime.utcnow()
        
        all_satisfied = all(r.is_satisfied for r in request.additional_info_requests)
        if all_satisfied and request.status == RequestStatus.ADDITIONAL_INFO_REQUIRED:
            old_status = request.status
            request.status = RequestStatus.UNDER_VERIFICATION
            request.updated_at = datetime.utcnow()
            self._add_status_history(request, old_status, RequestStatus.UNDER_VERIFICATION, user.id, "All additional information provided")
        
        self.db.commit()
        self.db.refresh(info_request)
        
        self._log_audit(user, "additional_info_submitted", "assistance_request", request.id, f"Submitted additional info for {request.request_number}: {info_request.field_name}")
        self._create_notification(request.assigned_worker_id or request.organization_id, "Additional Information Received", f"Beneficiary provided additional information for request {request.request_number}.")
        return info_request

    def _add_status_history(self, request: AssistanceRequest, previous_status: Optional[RequestStatus], new_status: RequestStatus, changed_by: int, reason: str):
        history = RequestStatusHistory(
            request_id=request.id,
            previous_status=previous_status,
            new_status=new_status,
            changed_by=changed_by,
            reason=reason,
        )
        self.db.add(history)

    def _create_notification(self, user_id: Optional[int], title: str, message: str):
        if user_id:
            notification = Notification(
                user_id=user_id,
                title=title,
                message=message,
                type="info",
            )
            self.db.add(notification)
            self.db.commit()

    def _log_audit(self, user: User, action: str, resource_type: str, resource_id: int, details: str):
        audit = AuditEvent(
            user_id=user.id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            success=True
        )
        self.db.add(audit)
        self.db.commit()