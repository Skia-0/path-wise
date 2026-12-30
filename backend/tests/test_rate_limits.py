"""
Tests for the AI-backed endpoints: they are rate limited, and they still accept requests in the normal shape

Supabase and the AI providers are replaced with fakes, so these run offline.
"""
import sys
import types

import pytest


@pytest.fixture()
def api(monkeypatch):
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY", "JWT_SECRET"):
        monkeypatch.setenv(k, "test-value")
    stub = types.ModuleType("supabase")
    stub.create_client = lambda url, key: types.SimpleNamespace(table=lambda name: None)
    stub.Client = object
    stub.ClientOptions = lambda **kwargs: kwargs
    monkeypatch.setitem(sys.modules, "supabase", stub)
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        monkeypatch.delitem(sys.modules, name, raising=False)

    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import paper2_service
    from app.services.auth_service import get_current_user

    app.dependency_overrides[get_current_user] = lambda: types.SimpleNamespace(id="user-1")
    yield types.SimpleNamespace(client=TestClient(app), service=paper2_service, app=app)
    app.dependency_overrides.clear()


def test_solution_endpoint_is_rate_limited(api, monkeypatch):
    # The service returns nothing, so every call is a 404. The limiter still counts them.
    monkeypatch.setattr(api.service, "get_solution", lambda question_id: None)
    codes = [api.client.get("/api/v1/paper2/solution/q1").status_code for _ in range(21)]
    assert codes[:20] == [404] * 20
    assert codes[20] == 429


def test_ai_routes_require_login(api):
    api.app.dependency_overrides.clear()  # use the real login check
    eval_body = {"sub_question_id": "q1", "student_answer": "x"}
    assert api.client.post("/api/v1/rag/eval-paper2", json=eval_body).status_code in (401, 403)
    notes_body = {"subject": "Core Mathematics", "topic_code": "CM-02"}
    assert api.client.post("/api/v1/rag/summarize-notes", json=notes_body).status_code in (401, 403)


def test_ai_routes_accept_the_body_when_logged_in(api, monkeypatch):
    # No AI provider is called: the stub returns nothing, so the rule-based fallback is used.
    from app.services import rag_evaluator
    monkeypatch.setattr(rag_evaluator, "generate_with_fallback", lambda prompt: (None, None))

    eval_body = {"sub_question_id": "q1", "student_answer": "x"}
    r = api.client.post("/api/v1/rag/eval-paper2", json=eval_body)
    assert r.status_code == 200
    assert r.json()["is_ai_evaluated"] is False

    notes_body = {"subject": "Core Mathematics", "topic_code": "CM-02"}
    r = api.client.post("/api/v1/rag/summarize-notes", json=notes_body)
    assert r.status_code == 200
    assert r.json()["is_ai_generated"] is False
