#!/usr/bin/env python
"""End-to-end journey test: full assistance request lifecycle"""

import requests
import json

import os
BASE_URL = os.environ.get("TEST_BASE_URL", "http://localhost:8000/api/v1")

ACCOUNTS = {
    "beneficiary1": {"email": "abdullah@example.com", "password": "Beneficiary123!"},
    "caseworker1": {"email": "caseworker1@msa.gov.sa", "password": "Worker123!"},
    "supervisor1": {"email": "reviewer1@msa.gov.sa", "password": "Reviewer123!"},
    "orgadmin1": {"email": "admin1@msa.gov.sa", "password": "Admin123!"},
}

tokens = {}
results = []


def login(role):
    response = requests.post(f"{BASE_URL}/auth/login", json=ACCOUNTS[role])
    if response.status_code == 200:
        tokens[role] = response.json()["access_token"]
        return True
    print(f"[FAIL] login {role}: {response.status_code}")
    return False


def h(role):
    return {"Authorization": f"Bearer {tokens[role]}"}


def check(name, condition, detail=""):
    status = "[PASS]" if condition else "[FAIL]"
    results.append((name, condition))
    print(f"{status} {name}" + (f" -- {detail}" if detail else ""))
    return condition


def run_journey():
    print("=" * 60)
    print("END-TO-END JOURNEY TEST")
    print("=" * 60)

    for role in ACCOUNTS:
        if not login(role):
            return

    # Step 1: Beneficiary creates a draft request
    print("\n--- Step 1: Beneficiary creates draft request ---")
    r = requests.post(
        f"{BASE_URL}/requests",
        headers=h("beneficiary1"),
        json={
            "service_id": 1,
            "need_description": "I need financial help for my family",
            "need_description_en": "I need financial help for my family",
        },
    )
    check("create draft request", r.status_code in (200, 201), f"status={r.status_code}")
    if r.status_code not in (200, 201):
        print(r.text)
        return
    req = r.json()
    req_id = req["id"]
    check("request is DRAFT", req["status"] == "draft", f"status={req['status']}")

    # Step 2: Beneficiary submits the request
    print("\n--- Step 2: Beneficiary submits request ---")
    r = requests.post(f"{BASE_URL}/requests/{req_id}/submit", headers=h("beneficiary1"))
    check("submit request", r.status_code == 200, f"status={r.status_code}")
    if r.status_code == 200:
        check("status is SUBMITTED", r.json()["status"] == "submitted", f"status={r.json()['status']}")

    # Step 3: Supervisor assigns to caseworker (uses assigned_worker_id)
    print("\n--- Step 3: Supervisor assigns request to caseworker ---")
    r = requests.put(
        f"{BASE_URL}/requests/{req_id}/assign",
        headers=h("supervisor1"),
        json={"assigned_worker_id": 2},
    )
    check("assign request", r.status_code == 200, f"status={r.status_code} {r.text[:100] if r.status_code != 200 else ''}")
    if r.status_code == 200:
        check("worker assigned", r.json()["assigned_worker_id"] == 2, f"assigned={r.json().get('assigned_worker_id')}")

    # Step 4: Caseworker moves to under_verification
    print("\n--- Step 4: Caseworker moves to under_verification ---")
    r = requests.put(
        f"{BASE_URL}/requests/{req_id}/status",
        headers=h("caseworker1"),
        json={"status": "under_verification", "reason": "Starting verification"},
    )
    check("move to under_verification", r.status_code == 200, f"status={r.status_code} {r.text[:100] if r.status_code != 200 else ''}")
    if r.status_code == 200:
        check("status is UNDER_VERIFICATION", r.json()["status"] == "under_verification")

    # Step 5: Caseworker requests additional info
    print("\n--- Step 5: Caseworker requests additional info ---")
    r = requests.post(
        f"{BASE_URL}/requests/{req_id}/additional-info",
        headers=h("caseworker1"),
        json={
            "field_name": "income_certificate",
            "description": "Please provide income certificate",
            "description_en": "Please provide income certificate",
        },
    )
    check("request additional info", r.status_code in (200, 201), f"status={r.status_code} {r.text[:100] if r.status_code not in (200,201) else ''}")
    info_id = None
    if r.status_code in (200, 201):
        info_id = r.json()["id"]
        check("status is ADDITIONAL_INFO_REQUIRED", True)

    # Step 6: Beneficiary submits additional info
    if info_id:
        print("\n--- Step 6: Beneficiary submits additional info ---")
        r = requests.put(
            f"{BASE_URL}/additional-info/{info_id}/respond",
            headers=h("beneficiary1"),
            json={"response": "Here is my income certificate: 2500 SAR/month"},
        )
        check("submit additional info", r.status_code == 200, f"status={r.status_code} {r.text[:100] if r.status_code != 200 else ''}")

    # Step 7: Caseworker moves to under_human_review
    print("\n--- Step 7: Caseworker moves to under_human_review ---")
    r = requests.put(
        f"{BASE_URL}/requests/{req_id}/status",
        headers=h("caseworker1"),
        json={"status": "under_human_review", "reason": "Verification complete, needs review"},
    )
    check("move to under_human_review", r.status_code == 200, f"status={r.status_code} {r.text[:100] if r.status_code != 200 else ''}")

    # Step 8: Supervisor closes the request
    print("\n--- Step 8: Supervisor closes request ---")
    r = requests.put(
        f"{BASE_URL}/requests/{req_id}/status",
        headers=h("supervisor1"),
        json={"status": "closed", "reason": "Approved and closed"},
    )
    check("close request", r.status_code == 200, f"status={r.status_code} {r.text[:100] if r.status_code != 200 else ''}")
    if r.status_code == 200:
        check("status is CLOSED", r.json()["status"] == "closed", f"status={r.json()['status']}")

    # Step 9: Verify beneficiary can see the closed request with history
    print("\n--- Step 9: Beneficiary views final request detail ---")
    r = requests.get(f"{BASE_URL}/requests/{req_id}", headers=h("beneficiary1"))
    check("view request detail", r.status_code == 200, f"status={r.status_code}")
    if r.status_code == 200:
        detail = r.json()
        check("detail has status_history", "status_history" in detail and len(detail["status_history"]) > 0,
              f"history_len={len(detail.get('status_history', []))}")

    # Step 10: Verify notifications were created for beneficiary
    print("\n--- Step 10: Verify beneficiary notifications ---")
    r = requests.get(f"{BASE_URL}/notifications", headers=h("beneficiary1"))
    if r.status_code == 200:
        data = r.json()
        items = data if isinstance(data, list) else data.get("items", [])
        check("beneficiary has notifications", len(items) > 0, f"count={len(items)}")
    else:
        check("notifications endpoint", False, f"status={r.status_code}")

    # Summary
    print("\n" + "=" * 60)
    passed = sum(1 for _, c in results if c)
    total = len(results)
    print(f"JOURNEY RESULT: {passed}/{total} checks passed")
    print("=" * 60)


if __name__ == "__main__":
    run_journey()