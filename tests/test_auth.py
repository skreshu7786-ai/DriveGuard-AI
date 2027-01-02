"""Authentication, JWT, password hashing, and RBAC tests."""
from app.security import hash_password, verify_password


def test_password_hashing_roundtrip():
    raw = "SecurePass@99!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass!", hashed) is False


def test_register_login_logout_flow(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "newdriver.test@driveguard-demo.com",
            "full_name": "Test Driver",
            "password": "TestPassword@1!",
            "role": "driver",
            "license_number": "TS99-TEST-001",
            "blood_group": "B+",
        },
    )
    assert reg.status_code == 201, reg.text
    tok = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "driver"

    dup = client.post(
        "/api/auth/register",
        json={
            "email": "newdriver.test@driveguard-demo.com",
            "full_name": "Dup",
            "password": "TestPassword@1!",
            "role": "driver",
        },
    )
    assert dup.status_code == 409

    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200


def test_rbac_blocks_unauthorized_roles(client, driver_headers, responder_headers):
    # Unauthenticated rejected
    assert client.get("/api/admin/users").status_code == 401
    # Driver cannot access admin or analytics
    assert client.get("/api/admin/users", headers=driver_headers).status_code == 403
    assert client.get("/api/analytics/summary", headers=driver_headers).status_code == 403
    # Responder can view analytics but cannot list/manage users
    assert client.get("/api/analytics/summary", headers=responder_headers).status_code == 200
    assert client.get("/api/admin/users", headers=responder_headers).status_code == 403


def test_public_signup_cannot_create_privileged_accounts(client):
    for role in ("responder", "admin"):
        res = client.post(
            "/api/auth/register",
            json={
                "email": f"signup.{role}@example.com",
                "full_name": "Public Signup",
                "password": "Password@123!",
                "role": role,
            },
        )
        assert res.status_code == 422
