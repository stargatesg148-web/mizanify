import os
os.environ.setdefault("AI_ENABLED", "true")
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("AI_PROVIDER", "gemini")

from unittest.mock import patch, MagicMock
from app.models import Conversation, ConversationMessage
from app.core.config import settings


def _create_conv(client, token):
    r = client.post("/api/v1/agent/conversations", json={"title": "t"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _enable(monkeypatch):
    monkeypatch.setattr(settings, "AI_ENABLED", True)
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.8-flash")


def test_retry_success_after_503(seed, client, monkeypatch):
    _enable(monkeypatch)
    token = seed["tokens"]["ben1"]
    cid = _create_conv(client, token)
    client.post(f"/api/v1/agent/conversations/{cid}/messages", json={"role": "user", "content": "hi"}, headers={"Authorization": f"Bearer {token}"})
    msgs = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    user_msg = [m for m in msgs if m["role"] == "user"][0]
    with patch("google.genai.Client") as mc:
        inst = MagicMock()
        mc.return_value = inst
        resp = MagicMock()
        resp.text = "RETRY OK"
        inst.models.generate_content.return_value = resp
        rr = client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {token}"})
    assert rr.status_code == 201, rr.text
    assert rr.json()["ai_status"] == "AI_RESPONSE_GENERATED"
    msgs2 = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    assert sum(1 for m in msgs2 if m["role"] == "assistant") == 1
    assert sum(1 for m in msgs2 if m["role"] == "user") == 1


def test_retry_failure_preserves_user_msg(seed, client, monkeypatch):
    _enable(monkeypatch)
    token = seed["tokens"]["ben1"]
    cid = _create_conv(client, token)
    client.post(f"/api/v1/agent/conversations/{cid}/messages", json={"role": "user", "content": "hi"}, headers={"Authorization": f"Bearer {token}"})
    msgs = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    user_msg = [m for m in msgs if m["role"] == "user"][0]
    with patch("google.genai.Client") as mc:
        inst = MagicMock()
        mc.return_value = inst
        inst.models.generate_content.side_effect = Exception("503 boom")
        rr = client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {token}"})
    assert rr.status_code == 502
    msgs2 = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    assert sum(1 for m in msgs2 if m["role"] == "user") == 1
    assert sum(1 for m in msgs2 if m["role"] == "assistant") == 0


def test_retry_no_duplicate_assistant(seed, client, monkeypatch):
    _enable(monkeypatch)
    token = seed["tokens"]["ben1"]
    cid = _create_conv(client, token)
    client.post(f"/api/v1/agent/conversations/{cid}/messages", json={"role": "user", "content": "hi"}, headers={"Authorization": f"Bearer {token}"})
    msgs = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    user_msg = [m for m in msgs if m["role"] == "user"][0]
    with patch("google.genai.Client") as mc:
        inst = MagicMock()
        mc.return_value = inst
        resp = MagicMock()
        resp.text = "OK1"
        inst.models.generate_content.return_value = resp
        client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {token}"})
        rr2 = client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {token}"})
    assert rr2.status_code == 201
    msgs2 = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    assert sum(1 for m in msgs2 if m["role"] == "assistant") == 1


def test_retry_unauthorized(seed, client, monkeypatch):
    _enable(monkeypatch)
    t1 = seed["tokens"]["ben1"]
    t2 = seed["tokens"]["ben2"]
    cid = _create_conv(client, t1)
    client.post(f"/api/v1/agent/conversations/{cid}/messages", json={"role": "user", "content": "hi"}, headers={"Authorization": f"Bearer {t1}"})
    msgs = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {t1}"}).json()
    user_msg = [m for m in msgs if m["role"] == "user"][0]
    rr = client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {t2}"})
    assert rr.status_code == 404


def test_retry_cross_org(seed, client, monkeypatch):
    _enable(monkeypatch)
    t1 = seed["tokens"]["ben1"]
    t3 = seed["tokens"]["ben3"]
    cid = _create_conv(client, t1)
    client.post(f"/api/v1/agent/conversations/{cid}/messages", json={"role": "user", "content": "hi"}, headers={"Authorization": f"Bearer {t1}"})
    msgs = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {t1}"}).json()
    user_msg = [m for m in msgs if m["role"] == "user"][0]
    rr = client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {t3}"})
    assert rr.status_code == 404

import concurrent.futures

def test_concurrent_retry_no_duplicate(seed, client, monkeypatch):
    _enable(monkeypatch)
    token = seed["tokens"]["ben1"]
    cid = _create_conv(client, token)
    client.post(f"/api/v1/agent/conversations/{cid}/messages", json={"role": "user", "content": "hi"}, headers={"Authorization": f"Bearer {token}"})
    msgs = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    user_msg = [m for m in msgs if m["role"] == "user"][0]

    def do_retry():
        with patch("google.genai.Client") as mc:
            inst = MagicMock()
            mc.return_value = inst
            resp = MagicMock()
            resp.text = "CONCURRENT OK"
            inst.models.generate_content.return_value = resp
            return client.post(f"/api/v1/agent/conversations/{cid}/retry", json={"user_message_id": user_msg["id"]}, headers={"Authorization": f"Bearer {token}"})

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(do_retry)
        f2 = ex.submit(do_retry)
        r1 = f1.result()
        r2 = f2.result()

    assert r1.status_code in (201,), r1.text
    assert r2.status_code in (201,), r2.text
    msgs2 = client.get(f"/api/v1/agent/conversations/{cid}/messages", headers={"Authorization": f"Bearer {token}"}).json()
    assert sum(1 for m in msgs2 if m["role"] == "user") == 1
    assert sum(1 for m in msgs2 if m["role"] == "assistant") == 1
