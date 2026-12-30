"""
Tests for the profile page API, account deletion and the practice summary.

Supabase is replaced by an in-memory fake, so these run offline.
"""
import sys
import types

import pytest


class _Query:
    def __init__(self, fake, table):
        self.fake, self.table, self.filters, self.action, self.values = fake, table, [], "select", None

    def delete(self):
        self.action = "delete"
        return self

    def update(self, values):
        self.action, self.values = "update", values
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def execute(self):
        if self.table == self.fake.broken_table:
            raise RuntimeError("database error")
        rows = self.fake.db.setdefault(self.table, [])
        hits = [r for r in rows if all(r.get(c) == v for c, v in self.filters)]
        if self.action == "delete":
            self.fake.db[self.table] = [r for r in rows if r not in hits]
        elif self.action == "update":
            for r in hits:
                r.update(self.values)
        return types.SimpleNamespace(data=hits)


class _FakeSupabase:
    def __init__(self):
        self.db, self.users, self.broken_table = {}, {"user-1", "user-2"}, None
        user = types.SimpleNamespace(id="user-1", email="ama.test@gmail.com", created_at="2026-12-24T10:00:00Z",
                                     user_metadata={"full_name": "Ama Mensah", "first_name": "Ama"})

        def sign_in(creds):
            if creds != {"email": "ama.test@gmail.com", "password": "Right1!"}:
                raise ValueError("Invalid login credentials")
            return types.SimpleNamespace(user=user)

        self.auth = types.SimpleNamespace(
            sign_in_with_password=sign_in,
            admin=types.SimpleNamespace(
                get_user_by_id=lambda uid: types.SimpleNamespace(user=user),
                delete_user=self.users.remove,
            ),
        )

    def table(self, name):
        return _Query(self, name)


@pytest.fixture()
def env(monkeypatch):
    fake = _FakeSupabase()
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY", "JWT_SECRET"):
        monkeypatch.setenv(k, "test-value")
    stub = types.ModuleType("supabase")
    stub.create_client = lambda url, key: fake
    stub.Client = object
    stub.ClientOptions = lambda **kwargs: kwargs
    monkeypatch.setitem(sys.modules, "supabase", stub)
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        monkeypatch.delitem(sys.modules, name, raising=False)

    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import auth_service, practice_service

    for table in auth_service.USER_DATA_TABLES:
        fake.db[table] = [{"user_id": "user-1"}, {"user_id": "user-2"}]
    token = auth_service.create_access_token("user-1", "ama.test@gmail.com", "Ama")
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    return types.SimpleNamespace(client=client, fake=fake, auth=auth_service, practice=practice_service)


def _delete(env, password):
    return env.client.post("/api/v1/auth/delete-account", json={"password": password})


def test_profile_shows_the_stored_name_and_join_date(env):
    body = env.client.get("/api/v1/auth/profile").json()
    assert body == {"email": "ama.test@gmail.com", "full_name": "Ama Mensah", "created_at": "2026-12-24T10:00:00Z",
                    "is_researcher": False}


def test_wrong_password_deletes_nothing(env):
    assert _delete(env, "Wrong1!").status_code == 403
    assert "user-1" in env.fake.users
    assert all(len(env.fake.db[t]) == 2 for t in env.auth.USER_DATA_TABLES)


def test_delete_removes_only_the_signed_in_user(env):
    assert _delete(env, "Right1!").status_code == 200
    assert env.fake.users == {"user-2"}
    assert all(env.fake.db[t] == [{"user_id": "user-2"}] for t in env.auth.USER_DATA_TABLES)


def test_failed_delete_keeps_the_sign_in_account_so_the_user_can_retry(env):
    env.fake.broken_table = "sus_responses"
    assert _delete(env, "Right1!").status_code == 503
    assert "user-1" in env.fake.users
    env.fake.broken_table = None
    assert _delete(env, "Right1!").status_code == 200
    assert env.fake.users == {"user-2"}


def test_delete_requires_login(env):
    r = env.client.post("/api/v1/auth/delete-account", json={"password": "Right1!"}, headers={"Authorization": ""})
    assert r.status_code in (401, 403)


def test_summary_leaves_i_dont_know_out_of_attempts(env):
    env.fake.db["practice_sessions"] = [{"id": "s1", "user_id": "user-1"}]
    graded = {"q1": ("A", True), "q2": ("B", False), "q3": ("E", False), "q4": ("C", True)}
    env.practice._save_session_summary("user-1", "s1", graded)
    row = env.fake.db["practice_sessions"][0]
    assert (row["questions_attempted"], row["questions_correct"], row["accuracy"]) == (3, 2, 66.67)


def test_summary_failure_does_not_raise(env):
    env.fake.broken_table = "practice_sessions"
    env.practice._save_session_summary("user-1", "s1", {"q1": ("E", False)})
