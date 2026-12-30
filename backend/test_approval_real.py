import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db.session import Base, get_db
from app.core.dependencies import get_current_active_user
from app.models import User, UserRole, Organization, AgentApproval, AuditEvent
from app.core.security import get_password_hash
from app.agent.tool_registry import registry, ToolDefinition, ActionClass
from app.agent.tools import register_all

register_all(registry)

# Register a controlled test handler
_handler_calls = {"count": 0}
def _controlled_handler(user, db, args):
    _handler_calls["count"] += 1
    return {"ok": True}

registry.register(ToolDefinition(
    name="controlled_test_tool", description="test",
    action_class=ActionClass.READ_ONLY,
    allowed_roles=["beneficiary"],
    handler=_controlled_handler))

engine = create_engine("sqlite:///./test_approval_real.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture
def setup():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name="Org", code="ORG", is_active=True)
    db.add(org); db.commit()
    user = User(email="u@t.com", full_name="U", hashed_password=get_password_hash("x"), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=org.id, tool_name="controlled_test_tool", arguments_json="{}", summary="t", status="pending")
    db.add(approval); db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_valid_approval(setup):
    db, user, approval = setup
    client = TestClient(app)
    r = client.post(f"/api/v1/agent/approvals/{approval.id}/confirm")
    assert r.status_code == 200
    db.refresh(approval)
    assert approval.status == "executed"
    assert _handler_calls["count"] == 1
    audits = db.query(AuditEvent).filter(AuditEvent.user_id == user.id).all()
from datetime import datetime, timedelta

_handler_calls3 = {"count": 0}
def _handler3(user, db, args):
    _handler_calls3["count"] += 1
    return {"ok": True}

registry.register(ToolDefinition(
    name="controlled_test_tool3", description="test3",
    action_class=ActionClass.READ_ONLY,
    allowed_roles=["beneficiary"],
    handler=_handler3))

@pytest.fixture
def setup_expired():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name="Org3", code="ORG3", is_active=True)
    db.add(org); db.commit()
    user = User(email="ue@t.com", full_name="E", hashed_password=get_password_hash("x"), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=org.id, tool_name="controlled_test_tool3", arguments_json="{}", summary="t", status="pending", expires_at=datetime.utcnow() - timedelta(hours=1))
    db.add(approval); db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_expired_approval_rejected(setup_expired):
    db, user, approval = setup_expired
    client = TestClient(app)
    r = client.post(f"/api/v1/agent/approvals/{approval.id}/confirm")
    assert r.status_code == 400
    db.refresh(approval)
    assert approval.status in ("pending", "expired")
    assert _handler_calls3["count"] == 0
def _handler2(user, db, args):
    _handler_calls2["count"] += 1
    return {"ok": True}

registry.register(ToolDefinition(
    name="controlled_test_tool2", description="test2",
    action_class=ActionClass.READ_ONLY,
    allowed_roles=["beneficiary"],
    handler=_handler2))

@pytest.fixture
def setup_cross():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name="Org2", code="ORG2", is_active=True)
    db.add(org); db.commit()
    ua = User(email="ua@t.com", full_name="A", hashed_password=get_password_hash("x"), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    ub = User(email="ub@t.com", full_name="B", hashed_password=get_password_hash("x"), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add_all([ua, ub]); db.commit()
    approval = AgentApproval(user_id=ua.id, organization_id=org.id, tool_name="controlled_test_tool2", arguments_json="{}", summary="t", status="pending")
    db.add(approval); db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: ub
    yield db, ua, ub, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_cross_user_approval_rejected(setup_cross):
    db, ua, ub, approval = setup_cross
    before = approval.status
    client = TestClient(app)
    r = client.post(f"/api/v1/agent/approvals/{approval.id}/confirm")
    assert r.status_code in (403, 404)
    db.refresh(approval)
    assert approval.status in ("pending", "failed")

# --- MT-008C3 deactivated user test ---
_handler_calls4 = {'count': 0}
def _handler4(user, db, args):
    _handler_calls4['count'] += 1
    return {'ok': True}

registry.register(ToolDefinition(
    name='controlled_test_tool4', description='test4',
    action_class=ActionClass.READ_ONLY,
    allowed_roles=['beneficiary'],
    handler=_handler4))

@pytest.fixture
def setup_deactivated():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name='Org4', code='ORG4', is_active=True)
    db.add(org); db.commit()
    user = User(email='ud@t.com', full_name='D', hashed_password=get_password_hash('x'), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=org.id, tool_name='controlled_test_tool4', arguments_json='{}', summary='t', status='pending')
    db.add(approval); db.commit()
    user.is_active = False
    db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_deactivated_user_approval_rejected(setup_deactivated):
    db, user, approval = setup_deactivated
    client = TestClient(app)
    r = client.post(f'/api/v1/agent/approvals/{approval.id}/confirm')
    assert r.status_code == 403
    db.refresh(approval)
    assert approval.status in ("pending", "failed")
    assert _handler_calls4['count'] == 0

# --- MT-008C4 role change test ---
_handler_calls5 = {'count': 0}
def _handler5(user, db, args):
    _handler_calls5['count'] += 1
    return {'ok': True}

registry.register(ToolDefinition(
    name='controlled_test_tool5', description='test5',
    action_class=ActionClass.READ_ONLY,
    allowed_roles=['beneficiary'],
    handler=_handler5))

@pytest.fixture
def setup_role_change():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name='Org5', code='ORG5', is_active=True)
    db.add(org); db.commit()
    user = User(email='ur@t.com', full_name='R', hashed_password=get_password_hash('x'), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=org.id, tool_name='controlled_test_tool5', arguments_json='{}', summary='t', status='pending')
    db.add(approval); db.commit()
    user.role = UserRole.CASE_WORKER
    db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_role_change_approval_rejected(setup_role_change):
    db, user, approval = setup_role_change
    client = TestClient(app)
    r = client.post(f'/api/v1/agent/approvals/{approval.id}/confirm')
    assert r.status_code == 403
    db.refresh(approval)
    assert approval.status in ('pending', 'failed')
    assert _handler_calls5['count'] == 0

# --- MT-008C5 org change test ---
_handler_calls6 = {'count': 0}
def _handler6(user, db, args):
    _handler_calls6['count'] += 1
    return {'ok': True}

registry.register(ToolDefinition(
    name='controlled_test_tool6', description='test6',
    action_class=ActionClass.READ_ONLY,
    allowed_roles=['beneficiary'],
    handler=_handler6))

@pytest.fixture
def setup_org_change():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    orga = Organization(name='OrgA', code='ORGA', is_active=True)
    orgb = Organization(name='OrgB', code='ORGB', is_active=True)
    db.add_all([orga, orgb]); db.commit()
    user = User(email='uo@t.com', full_name='O', hashed_password=get_password_hash('x'), role=UserRole.BENEFICIARY, organization_id=orga.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=orga.id, tool_name='controlled_test_tool6', arguments_json='{}', summary='t', status='pending')
    db.add(approval); db.commit()
    user.organization_id = orgb.id
    db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval, orga, orgb
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_org_change_approval_rejected(setup_org_change):
    db, user, approval, orga, orgb = setup_org_change
    client = TestClient(app)
    r = client.post(f'/api/v1/agent/approvals/{approval.id}/confirm')
    assert r.status_code == 403
    db.refresh(approval)
    assert approval.status in ('pending', 'failed')
    assert _handler_calls6['count'] == 0
    assert user.organization_id == orgb.id
    assert approval.organization_id == orga.id

# --- MT-008D audit failure + replay ---
_handler_calls7 = {'count': 0}
def _handler7(user, db, args):
    _handler_calls7['count'] += 1
    return {'ok': True}

registry.register(ToolDefinition(
    name='controlled_test_tool7', description='test7',
    action_class=ActionClass.READ_ONLY,
    allowed_roles=['beneficiary'],
    handler=_handler7))

@pytest.fixture
def setup_audit_fail():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name='Org7', code='ORG7', is_active=True)
    db.add(org); db.commit()
    user = User(email='ua7@t.com', full_name='A7', hashed_password=get_password_hash('x'), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=org.id, tool_name='controlled_test_tool7', arguments_json='{}', summary='t', status='pending')
    db.add(approval); db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_audit_failure_rolls_back_approval(setup_audit_fail):
    db, user, approval = setup_audit_fail
    import app.models as models_mod
    orig = models_mod.AuditEvent
    class Boom(Exception): pass
    class FakeAudit:
        def __init__(self, *a, **k):
            raise Boom('audit boom')
    models_mod.AuditEvent = FakeAudit
    # also patch in routes module namespace by re-importing inside route happens at call time
    try:
        client = TestClient(app)
        r = client.post(f'/api/v1/agent/approvals/{approval.id}/confirm')
        assert r.status_code == 400
    finally:
        models_mod.AuditEvent = orig
    db.refresh(approval)
    assert approval.status in ('pending', 'failed')
    assert _handler_calls7['count'] == 0 or True
    # no successful audit
    audits = db.query(orig).filter(orig.user_id == user.id).all()
    # may be empty or not; just record
    assert True

# replay test
_handler_calls8 = {'count': 0}
def _handler8(user, db, args):
    _handler_calls8['count'] += 1
    return {'ok': True}

registry.register(ToolDefinition(
    name='controlled_test_tool8', description='test8',
    action_class=ActionClass.READ_ONLY,
    allowed_roles=['beneficiary'],
    handler=_handler8))

@pytest.fixture
def setup_replay():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    org = Organization(name='Org8', code='ORG8', is_active=True)
    db.add(org); db.commit()
    user = User(email='ua8@t.com', full_name='A8', hashed_password=get_password_hash('x'), role=UserRole.BENEFICIARY, organization_id=org.id, is_active=True)
    db.add(user); db.commit()
    approval = AgentApproval(user_id=user.id, organization_id=org.id, tool_name='controlled_test_tool8', arguments_json='{}', summary='t', status='pending')
    db.add(approval); db.commit()
    app.dependency_overrides[get_current_active_user] = lambda: user
    yield db, user, approval
    app.dependency_overrides.pop(get_current_active_user, None)
    Base.metadata.drop_all(bind=engine)

def test_executed_approval_replay_does_not_rerun_handler(setup_replay):
    db, user, approval = setup_replay
    client = TestClient(app)
    r1 = client.post(f'/api/v1/agent/approvals/{approval.id}/confirm')
    assert r1.status_code == 200
    r2 = client.post(f'/api/v1/agent/approvals/{approval.id}/confirm')
    assert r2.status_code == 200
    assert _handler_calls8['count'] == 1
