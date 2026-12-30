#!/usr/bin/env python
"""Permission and isolation tests for MIZANIFY"""

import requests
import json

import os
BASE_URL = os.environ.get("TEST_BASE_URL", "http://localhost:8000/api/v1")

# Test accounts
ACCOUNTS = {
    "platform_admin": {"email": "sysadmin@msa.gov.sa", "password": "SysAdmin123!"},
    "org1_admin": {"email": "admin1@msa.gov.sa", "password": "Admin123!"},
    "org1_caseworker": {"email": "caseworker1@msa.gov.sa", "password": "Worker123!"},
    "org1_supervisor": {"email": "reviewer1@msa.gov.sa", "password": "Reviewer123!"},
    "org2_admin": {"email": "admin2@msa.gov.sa", "password": "Admin123!"},
    "org2_caseworker": {"email": "caseworker2@msa.gov.sa", "password": "Worker123!"},
    "beneficiary1": {"email": "abdullah@example.com", "password": "Beneficiary123!"},
    "beneficiary2": {"email": "aisha@example.com", "password": "Beneficiary123!"},
    "beneficiary3": {"email": "saud@example.com", "password": "Beneficiary123!"},
}

tokens = {}

def login(role):
    """Login and get access token"""
    creds = ACCOUNTS[role]
    response = requests.post(f"{BASE_URL}/auth/login", json=creds)
    if response.status_code == 200:
        data = response.json()
        tokens[role] = data["access_token"]
        print(f"[OK] {role} login successful")
        return data["access_token"]
    else:
        print(f"[FAIL] {role} login failed: {response.status_code} - {response.text}")
        return None

def get_headers(role):
    """Get authorization headers for a role"""
    return {"Authorization": f"Bearer {tokens[role]}"}

def test_health():
    """Test health endpoint (public)"""
    print("\n=== Testing Health Endpoint ===")
    response = requests.get(f"{BASE_URL}/health")
    print(f"Health: {response.json()}")

def test_auth_me(role):
    """Test /auth/me endpoint"""
    print(f"\n=== Testing /auth/me for {role} ===")
    response = requests.get(f"{BASE_URL}/auth/me", headers=get_headers(role))
    if response.status_code == 200:
        data = response.json()
        print(f"[OK] {role}: {data['email']} ({data['role']}) - Org: {data.get('organization_id')}")
    else:
        print(f"[FAIL] {role} failed: {response.status_code} - {response.text}")

def test_organizations(role):
    """Test organizations endpoint"""
    print(f"\n=== Testing /organizations for {role} ===")
    response = requests.get(f"{BASE_URL}/organizations", headers=get_headers(role))
    if response.status_code == 200:
        data = response.json()
        print(f"[OK] {role} can see {data['total']} organizations")
        for org in data['items']:
            print(f"  - {org['name']} ({org['code']})")
    else:
        print(f"[FAIL] {role} failed: {response.status_code} - {response.text}")

def test_services(role):
    """Test services endpoint"""
    print(f"\n=== Testing /services for {role} ===")
    response = requests.get(f"{BASE_URL}/services", headers=get_headers(role))
    if response.status_code == 200:
        data = response.json()
        # Handle both list and paginated response
        if isinstance(data, list):
            items = data
            total = len(data)
        else:
            items = data.get('items', [])
            total = data.get('total', 0)
        print(f"[OK] {role} can see {total} services")
        for svc in items:
            print(f"  - {svc['name']} (Org: {svc['organization_id']})")
    else:
        print(f"[FAIL] {role} failed: {response.status_code} - {response.text}")

def test_requests(role):
    """Test assistance requests endpoint"""
    print(f"\n=== Testing /requests for {role} ===")
    response = requests.get(f"{BASE_URL}/requests", headers=get_headers(role))
    if response.status_code == 200:
        data = response.json()
        print(f"[OK] {role} can see {data['total']} requests")
        for req in data['items']:
            print(f"  - {req['request_number']} (Status: {req['status']}, Org: {req['organization_id']})")
    else:
        print(f"[FAIL] {role} failed: {response.status_code} - {response.text}")

def test_beneficiaries(role):
    """Test beneficiaries endpoint"""
    print(f"\n=== Testing /beneficiaries for {role} ===")
    response = requests.get(f"{BASE_URL}/beneficiaries", headers=get_headers(role))
    if response.status_code == 200:
        data = response.json()
        items = data.get('items', [])
        total = data.get('total', 0)
        print(f"[OK] {role} can see {total} beneficiaries")
        for ben in items:
            print(f"  - ID: {ben['id']}, User ID: {ben['user_id']}, City: {ben['city']}")
    else:
        print(f"[FAIL] {role} failed: {response.status_code} - {response.text}")

def test_users(role):
    """Test users endpoint"""
    print(f"\n=== Testing /users for {role} ===")
    response = requests.get(f"{BASE_URL}/users", headers=get_headers(role))
    if response.status_code == 200:
        data = response.json()
        print(f"[OK] {role} can see {data['total']} users")
        for user in data['items']:
            print(f"  - {user['email']} ({user['role']}) - Org: {user.get('organization_id')}")
    else:
        print(f"[FAIL] {role} failed: {response.status_code} - {response.text}")

def test_cross_org_access():
    """Test cross-organization access restrictions"""
    print("\n=== Testing Cross-Organization Access ===")
    
    # Org1 caseworker trying to access org2 data
    print("\n--- Org1 CaseWorker accessing Org2 services ---")
    response = requests.get(f"{BASE_URL}/services", headers=get_headers("org1_caseworker"))
    if response.status_code == 200:
        data = response.json()
        # Handle both list and paginated response
        if isinstance(data, list):
            items = data
        else:
            items = data.get('items', [])
        org2_services = [s for s in items if s['organization_id'] == 2]
        if org2_services:
            print(f"[SECURITY ISSUE] Org1 caseworker can see {len(org2_services)} org2 services!")
        else:
            print("[OK] Org1 caseworker cannot see org2 services (correct isolation)")
    
    # Org1 caseworker trying to access org2 requests
    print("\n--- Org1 CaseWorker accessing Org2 requests ---")
    response = requests.get(f"{BASE_URL}/requests", headers=get_headers("org1_caseworker"))
    if response.status_code == 200:
        data = response.json()
        items = data.get('items', [])
        org2_requests = [r for r in items if r['organization_id'] == 2]
        if org2_requests:
            print(f"[SECURITY ISSUE] Org1 caseworker can see {len(org2_requests)} org2 requests!")
        else:
            print("[OK] Org1 caseworker cannot see org2 requests (correct isolation)")
    
    # Org2 caseworker trying to access org1 data
    print("\n--- Org2 CaseWorker accessing Org1 services ---")
    response = requests.get(f"{BASE_URL}/services", headers=get_headers("org2_caseworker"))
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list):
            items = data
        else:
            items = data.get('items', [])
        org1_services = [s for s in items if s['organization_id'] == 1]
        if org1_services:
            print(f"[SECURITY ISSUE] Org2 caseworker can see {len(org1_services)} org1 services!")
        else:
            print("[OK] Org2 caseworker cannot see org1 services (correct isolation)")

def test_role_permissions():
    """Test role-based permissions"""
    print("\n=== Testing Role-Based Permissions ===")
    
    # Platform admin should see everything
    print("\n--- Platform Admin (should see all) ---")
    response = requests.get(f"{BASE_URL}/organizations", headers=get_headers("platform_admin"))
    if response.status_code == 200:
        data = response.json()
        print(f"[OK] Platform admin sees {data['total']} organizations")
    
    response = requests.get(f"{BASE_URL}/users", headers=get_headers("platform_admin"))
    if response.status_code == 200:
        data = response.json()
        print(f"[OK] Platform admin sees {data['total']} users")
    
    # Org admin should see only their org
    print("\n--- Org1 Admin (should see only org1) ---")
    response = requests.get(f"{BASE_URL}/organizations", headers=get_headers("org1_admin"))
    if response.status_code == 200:
        data = response.json()
        org1_only = all(o['id'] == 1 for o in data['items'])
        if org1_only:
            print(f"[OK] Org1 admin sees only org1 ({data['total']} organizations)")
        else:
            print(f"[FAIL] Org1 admin sees other orgs!")
    
    # Beneficiary should only see their own data
    print("\n--- Beneficiary1 (should see only own requests) ---")
    response = requests.get(f"{BASE_URL}/requests", headers=get_headers("beneficiary1"))
    if response.status_code == 200:
        data = response.json()
        own_requests = all(r['beneficiary_id'] == 7 for r in data['items'])  # beneficiary1 user id
        if own_requests:
            print(f"[OK] Beneficiary1 sees only own requests ({data['total']} requests)")
        else:
            print(f"[FAIL] Beneficiary1 sees other requests!")
    
    # Case worker should see assigned requests
    print("\n--- Org1 CaseWorker (should see org1 requests) ---")
    response = requests.get(f"{BASE_URL}/requests", headers=get_headers("org1_caseworker"))
    if response.status_code == 200:
        data = response.json()
        org1_only = all(r['organization_id'] == 1 for r in data['items'])
        if org1_only:
            print(f"[OK] Org1 caseworker sees only org1 requests ({data['total']} requests)")
        else:
            print(f"[FAIL] Org1 caseworker sees other org requests!")

def test_request_actions():
    """Test request status transitions and assignments"""
    print("\n=== Testing Request Actions ===")
    
    # Org1 caseworker assigns request to themselves
    print("\n--- Org1 CaseWorker assigning REQ-2026-000001 ---")
    response = requests.put(
        f"{BASE_URL}/requests/1/assign",
        headers=get_headers("org1_caseworker"),
        json={"worker_id": 3}  # caseworker1 id
    )
    if response.status_code == 200:
        print("[OK] Caseworker can assign request to themselves")
    else:
        print(f"[FAIL] Assignment failed: {response.status_code} - {response.text}")
    
    # Org2 caseworker tries to assign org1 request (should fail)
    print("\n--- Org2 CaseWorker trying to assign org1 request ---")
    response = requests.put(
        f"{BASE_URL}/requests/1/assign",
        headers=get_headers("org2_caseworker"),
        json={"worker_id": 6}  # caseworker2 id
    )
    if response.status_code == 403 or response.status_code == 404:
        print("[OK] Org2 caseworker cannot assign org1 request (correct)")
    else:
        print(f"[SECURITY ISSUE] Org2 caseworker could assign org1 request! {response.status_code}")

def test_create_request():
    """Test creating new requests"""
    print("\n=== Testing Request Creation ===")
    
    # Beneficiary1 creates a new request
    print("\n--- Beneficiary1 creating new request ---")
    response = requests.post(
        f"{BASE_URL}/requests",
        headers=get_headers("beneficiary1"),
        json={
            "service_id": 1,
            "need_description": "New financial assistance request",
            "need_description_en": "New financial assistance request"
        }
    )
    if response.status_code == 201 or response.status_code == 200:
        print("[OK] Beneficiary can create request")
    else:
        print(f"[FAIL] Request creation failed: {response.status_code} - {response.text}")
    
    # Org1 admin creates a service
    print("\n--- Org1 Admin creating new service ---")
    response = requests.post(
        f"{BASE_URL}/services",
        headers=get_headers("org1_admin"),
        json={
            "name": "New Test Service",
            "name_en": "New Test Service",
            "description": "Test service",
            "description_en": "Test service",
            "category": "test",
            "eligibility_criteria": "Test criteria",
            "required_documents": "Test docs"
        }
    )
    if response.status_code == 201 or response.status_code == 200:
        print("[OK] Org admin can create service")
    else:
        print(f"[FAIL] Service creation failed: {response.status_code} - {response.text}")

def run_all_tests():
    """Run all permission and isolation tests"""
    print("=" * 60)
    print("MIZANIFY PERMISSION AND ISOLATION TESTS")
    print("=" * 60)
    
    # Login all accounts
    print("\n--- Logging in all accounts ---")
    for role in ACCOUNTS:
        login(role)
    
    # Test health
    test_health()
    
    # Test auth/me for all roles
    for role in ACCOUNTS:
        if role in tokens:
            test_auth_me(role)
    
    # Test data access for all roles
    for role in ["platform_admin", "org1_admin", "org1_caseworker", "org1_supervisor", 
                 "org2_admin", "org2_caseworker", "beneficiary1", "beneficiary2", "beneficiary3"]:
        if role in tokens:
            test_organizations(role)
            test_services(role)
            test_requests(role)
            test_beneficiaries(role)
            test_users(role)
    
    # Test cross-org isolation
    test_cross_org_access()
    
    # Test role permissions
    test_role_permissions()
    
    # Test request actions
    test_request_actions()
    
    # Test request creation
    test_create_request()
    
    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETED")
    print("=" * 60)

if __name__ == "__main__":
    run_all_tests()