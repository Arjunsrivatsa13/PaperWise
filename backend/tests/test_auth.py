from __future__ import annotations


def test_register_login_me_and_protected_routes(test_client):
    client = test_client["client"]

    # Unauthenticated access must fail
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/workspaces").status_code == 401

    # Register
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "researcher@university.edu",
            "full_name": "Dr. Ada Lovelace",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["access_token"]
    assert reg_data["user"]["email"] == "researcher@university.edu"

    # Duplicate email conflict
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "researcher@university.edu",
            "full_name": "Ada",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "researcher@university.edu", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login = client.post(
        "/api/auth/login",
        json={"email": "researcher@university.edu", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Dr. Ada Lovelace"

    # Default starter workspace created on registration
    ws_list = client.get("/api/workspaces", headers=headers)
    assert ws_list.status_code == 200
    assert len(ws_list.json()) == 1

    # Whitespace-only full name rejected with 422
    blank_name = client.post(
        "/api/auth/register",
        json={
            "email": "blank@university.edu",
            "full_name": "   ",
            "password": "StrongPassword123!",
        },
    )
    assert blank_name.status_code == 422

    # >72-byte password rejected cleanly with 422 (no bcrypt 500)
    long_pwd = client.post(
        "/api/auth/register",
        json={
            "email": "longpwd@university.edu",
            "full_name": "Long Password User",
            "password": "a" * 80,
        },
    )
    assert long_pwd.status_code == 422

    # Logout and log back in with case-insensitive email
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    relogin = client.post(
        "/api/auth/login",
        json={"email": "  Researcher@University.EDU ", "password": "StrongPassword123!"},
    )
    assert relogin.status_code == 200
    assert relogin.json()["access_token"]
