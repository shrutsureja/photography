import psycopg
from harness import PASSWORD, World, error_code, ok

EMAIL = "photographer@example.com"
LOGIN = "/api/v1/auth/login"


def test_login_me_logout(world: World) -> None:
    world.container.auth.create_user(EMAIL, PASSWORD)
    client = world.client()

    response = client.post(LOGIN, json={"email": " Photographer@Example.COM ", "password": PASSWORD})

    assert ok(response)["email"] == EMAIL
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "secure" not in cookie
    token = client.cookies["photo_session"]
    with psycopg.connect(world.database_url) as conn:
        assert conn.execute("SELECT count(*) FROM sessions WHERE token_hash = %s", (token,)).fetchone() == (
            0,
        )
    assert ok(client.get("/api/v1/auth/me"))["email"] == EMAIL
    ok(client.post("/api/v1/auth/logout"), 204)
    client.cookies.set("photo_session", token)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_a_wrong_password_and_an_unknown_email_look_the_same(world: World) -> None:
    world.container.auth.create_user(EMAIL, PASSWORD)
    client = world.client()

    wrong = client.post(LOGIN, json={"email": EMAIL, "password": "wrong password"})
    unknown = client.post(LOGIN, json={"email": "nobody@example.com", "password": "wrong password"})

    first, second = wrong.json()["error"], unknown.json()["error"]
    assert first | {"request_id": None} == second | {"request_id": None}
    assert error_code(wrong) == (401, "invalid_credentials")


def test_ten_failures_per_email_then_429(world: World) -> None:
    world.container.auth.create_user(EMAIL, PASSWORD)
    client = world.client()
    good = {"email": EMAIL, "password": PASSWORD}
    bad = {"email": EMAIL, "password": "wrong password"}
    for _ in range(9):
        assert client.post(LOGIN, json=bad).status_code == 401
    # Successful logins do not use up attempts.
    for _ in range(3):
        ok(client.post(LOGIN, json=good))
    assert client.post(LOGIN, json=bad).status_code == 401

    assert error_code(client.post(LOGIN, json=good)) == (429, "rate_limited")
    other = client.post(LOGIN, json={"email": "else@example.com", "password": "wrong password"})
    assert other.status_code == 401

    world.clock.advance(minutes=15, seconds=1)
    ok(client.post(LOGIN, json=good))


def test_rate_limit_keys_hold_no_email(world: World) -> None:
    world.client().post(LOGIN, json={"email": EMAIL, "password": "wrong password"})

    with psycopg.connect(world.database_url) as conn:
        keys = [row[0] for row in conn.execute("SELECT key FROM rate_limits").fetchall()]

    assert len(keys) == 1
    assert "photographer" not in keys[0]


def test_sessions_expire(world: World) -> None:
    studio = world.studio()

    world.clock.advance(days=15)

    assert studio.client.get("/api/v1/auth/me").status_code == 401
