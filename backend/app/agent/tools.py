from app.agent.tool_registry import ActionClass, ToolDefinition
from app.models import User, UserRole
from app.services.request_service import AssistanceRequestService
from app.schemas import AssistanceRequestCreate, AssistanceRequestUpdate, AdditionalInfoRequestCreate


def list_my_requests(user, db, args):
    svc = AssistanceRequestService(db)
    reqs, total = svc.list_requests(user, page=1, page_size=50)
    return [{"id": r.id, "request_number": r.request_number, "status": r.status.value if hasattr(r.status, 'value') else r.status} for r in reqs]


def get_request_status(user, db, args):
    rid = int(args.get("request_id"))
    svc = AssistanceRequestService(db)
    req = svc.get_request(rid, user)
    if not req:
        raise ValueError("Request not found")
    return {"id": req.id, "status": req.status.value if hasattr(req.status, 'value') else req.status, "request_number": req.request_number}


def get_request_timeline(user, db, args):
    rid = int(args.get("request_id"))
    svc = AssistanceRequestService(db)
    req = svc.get_request(rid, user)
    if not req:
        raise ValueError("Request not found")
    timeline = svc.get_case_timeline(rid, user)
    return timeline or []


def list_services(user, db, args):
    from app.models import Service
    query = db.query(Service).filter(Service.is_active == True)
    if user.organization_id is not None:
        query = query.filter(Service.organization_id == user.organization_id)
    else:
        # Platform admin / users without org: no cross-tenant service data
        query = query.filter(False)
    svcs = query.all()
    return [{"id": s.id, "name": s.name, "category": s.category} for s in svcs]


def get_notifications(user, db, args):
    from app.models import Notification
    notifs = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(20).all()
    return [{"id": n.id, "title": n.title, "is_read": n.is_read} for n in notifs]


def create_draft_request(user, db, args):
    svc = AssistanceRequestService(db)
    data = AssistanceRequestCreate(
        service_id=args["service_id"],
        need_description=args["need_description"],
        need_description_en=args.get("need_description_en"),
        additional_info=args.get("additional_info"),
    )
    req = svc.create_request(data, user)
    return {"id": req.id, "request_number": req.request_number, "status": req.status.value if hasattr(req.status, "value") else req.status}


def update_draft_request(user, db, args):
    svc = AssistanceRequestService(db)
    rid = int(args["request_id"])
    data = AssistanceRequestUpdate(
        need_description=args.get("need_description"),
        need_description_en=args.get("need_description_en"),
        additional_info=args.get("additional_info"),
    )
    req = svc.update_request(rid, data, user)
    if not req:
        raise ValueError("Request not found or not editable")
    return {"id": req.id, "request_number": req.request_number, "status": req.status.value if hasattr(req.status, "value") else req.status}


def submit_draft_request(user, db, args):
    svc = AssistanceRequestService(db)
    rid = int(args["request_id"])
    req = svc.submit_request(rid, user)
    if not req:
        raise ValueError("Request not found or not submittable")
    return {"id": req.id, "request_number": req.request_number, "status": req.status.value if hasattr(req.status, "value") else req.status}


def request_additional_info(user, db, args):
    svc = AssistanceRequestService(db)
    rid = int(args["request_id"])
    data = AdditionalInfoRequestCreate(
        field_name=args["field_name"],
        description=args.get("description"),
        description_en=args.get("description_en"),
    )
    info = svc.request_additional_info(rid, data, user)
    if not info:
        raise ValueError("Could not request additional info")
    return {"id": info.id, "request_id": info.request_id, "field_name": info.field_name}


def register_all(registry):
    registry.register(ToolDefinition(
        name="list_my_requests", description="List requests for the current user",
        action_class=ActionClass.READ_ONLY,
        allowed_roles=["beneficiary", "case_worker", "supervisor", "org_admin", "platform_admin"],
        handler=list_my_requests))
    registry.register(ToolDefinition(
        name="get_request_status", description="Get status of a request",
        action_class=ActionClass.READ_ONLY,
        allowed_roles=["beneficiary", "case_worker", "supervisor", "org_admin", "platform_admin"],
        handler=get_request_status))
    registry.register(ToolDefinition(
        name="get_request_timeline", description="Get timeline of a request",
        action_class=ActionClass.READ_ONLY,
        allowed_roles=["beneficiary", "case_worker", "supervisor", "org_admin", "platform_admin"],
        handler=get_request_timeline))
    registry.register(ToolDefinition(
        name="list_services", description="List available services",
        action_class=ActionClass.READ_ONLY,
        allowed_roles=["beneficiary", "case_worker", "supervisor", "org_admin", "platform_admin"],
        handler=list_services))
    registry.register(ToolDefinition(
        name="get_notifications", description="Get notifications for current user",
        action_class=ActionClass.READ_ONLY,
        allowed_roles=["beneficiary", "case_worker", "supervisor", "org_admin", "platform_admin"],
        handler=get_notifications))
    registry.register(ToolDefinition(
        name="create_draft_request", description="Create a draft assistance request",
        action_class=ActionClass.REVERSIBLE_WRITE,
        allowed_roles=["beneficiary"],
        handler=create_draft_request))
    registry.register(ToolDefinition(
        name="update_draft_request", description="Update a draft assistance request",
        action_class=ActionClass.REVERSIBLE_WRITE,
        allowed_roles=["beneficiary"],
        handler=update_draft_request))
    registry.register(ToolDefinition(
        name="submit_draft_request", description="Submit a draft assistance request",
        action_class=ActionClass.REVERSIBLE_WRITE,
        allowed_roles=["beneficiary"],
        handler=submit_draft_request))
    registry.register(ToolDefinition(
        name="request_additional_info", description="Request additional information",
        action_class=ActionClass.REVERSIBLE_WRITE,
        allowed_roles=["case_worker", "supervisor", "org_admin", "platform_admin"],
        handler=request_additional_info))
    # Dummy write tool for rejection testing
    registry.register(ToolDefinition(
        name="assign_case", description="Assign a case (write)",
        action_class=ActionClass.REVERSIBLE_WRITE,
        allowed_roles=["supervisor", "org_admin", "platform_admin"],
        handler=lambda u, d, a: None))
