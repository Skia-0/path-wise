"""
Integration tests for the Paper 2 practice API.

The Supabase client and the LLM are replaced by in-memory fakes, so these tests run offline
and need no .env file. They exercise the real FastAPI routes, routers, services and models.
"""
import sys
import types

import pytest


class _Query:
    def __init__(self, db, table):
        self.db, self.table, self.filters, self.max_rows = db, table, [], None

    def select(self, *a, **k):
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def limit(self, n):
        self.max_rows = n
        return self

    def upsert(self, rec, on_conflict=None):
        rows = [r for r in self.db.get(self.table, []) if r.get("cache_key") != rec.get("cache_key")]
        self.db[self.table] = rows + [rec]
        return self

    def insert(self, rec):
        self.db.setdefault(self.table, []).append(rec)
        return self

    def execute(self):
        rows = [r for r in self.db.get(self.table, []) if all(str(r.get(c)) == str(v) for c, v in self.filters)]
        if self.max_rows:
            rows = rows[: self.max_rows]
        return types.SimpleNamespace(data=rows)


class _FakeDB:
    def __init__(self):
        self.db = {
            "paper2_questions": [
                {"id": "q1", "subject": "Core Mathematics", "year": 2020, "question_number": 2, "sub_question": "b",
                 "topic_id": "CM-02", "question_text": "Evaluate (2m n^2 x)/(3m - n)", "has_diagram": False,
                 "diagram_url": None, "model_answer": "-24/11", "marks": 2},
                {"id": "q2", "subject": "Core Mathematics", "year": 2018, "question_number": 1, "sub_question": "a",
                 "topic_id": "CM-03", "question_text": "Share GHS 900 in the ratio 4:5", "has_diagram": True,
                 "diagram_url": "a/b.png", "model_answer": "400 and 500", "marks": 3},
            ],
            "canonical_topics": [{"id": "CM-02", "topic_name": "Algebra"}, {"id": "CM-03", "topic_name": "Ratio"}],
        }

    def table(self, name):
        return _Query(self.db, name)


GOOD_AI_REPLY = (
    '```json\n{"final_answer": "-24/11", "steps": [{"title": "Substitute", "working": "2(3)(4)(-1) = -24"},'
    '{"title": "Divide", "working": "-24/11"}], "key_formulae": ["substitution"], "common_mistake": "sign error",'
    ' "agrees_with_reference": true}\n```'
)


@pytest.fixture()
def env(monkeypatch):
    fake = _FakeDB()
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
    from app.services import paper2_service
    from app.services.auth_service import get_current_user

    calls = {"llm": 0}

    def fake_llm(prompt):
        calls["llm"] += 1
        return GOOD_AI_REPLY, "gemini"

    monkeypatch.setattr(paper2_service, "generate_with_fallback", fake_llm)
    app.dependency_overrides[get_current_user] = lambda: types.SimpleNamespace(id="user-1")
    yield types.SimpleNamespace(client=TestClient(app), db=fake, calls=calls, service=paper2_service)
    app.dependency_overrides.clear()


def test_meta_lists_topics_and_years(env):
    r = env.client.get("/api/v1/paper2/meta", params={"subject": "Core Mathematics"})
    assert r.status_code == 200
    body = r.json()
    assert {t["name"] for t in body["topics"]} == {"Algebra", "Ratio"}
    assert body["years"] == [2020, 2018]


def test_unknown_subject_is_rejected(env):
    r = env.client.get("/api/v1/paper2/meta", params={"subject": "Biology"})
    assert r.status_code == 422


def test_question_list_does_not_leak_reference_answer(env):
    r = env.client.get("/api/v1/paper2/questions", params={"subject": "Core Mathematics", "topic_id": "CM-02"})
    assert r.status_code == 200
    assert [q["id"] for q in r.json()] == ["q1"]
    assert "model_answer" not in r.text


def test_full_paper_mode_returns_year_in_order(env):
    r = env.client.get("/api/v1/paper2/questions", params={"subject": "Core Mathematics", "year": 2018})
    assert [q["id"] for q in r.json()] == ["q2"]


def test_solution_is_generated_once_then_served_from_cache(env):
    first = env.client.get("/api/v1/paper2/solution/q1")
    second = env.client.get("/api/v1/paper2/solution/q1")
    assert first.status_code == second.status_code == 200
    assert first.json()["final_answer"] == "-24/11"
    assert len(first.json()["steps"]) == 2
    assert env.calls["llm"] == 1


def test_missing_question_returns_404(env):
    assert env.client.get("/api/v1/paper2/solution/does-not-exist").status_code == 404


def test_ai_outage_falls_back_to_reference_answer_and_is_not_cached(env, monkeypatch):
    monkeypatch.setattr(env.service, "generate_with_fallback", lambda prompt: (None, None))
    r = env.client.get("/api/v1/paper2/solution/q2")
    assert r.status_code == 200
    assert r.json()["is_ai_generated"] is False
    assert r.json()["steps"][0]["working"] == "400 and 500"
    assert not env.db.db.get("ai_content_cache")


def test_self_mark_is_logged_as_event(env):
    r = env.client.post("/api/v1/paper2/self-mark", json={"question_id": "q1", "got_it": True})
    assert r.status_code == 200
    event = env.db.db["app_events"][0]
    assert event["event_type"] == "paper2_self_mark"
    assert event["metadata"] == {"question_id": "q1", "got_it": True}


def test_topic_mode_returns_every_part_of_a_matching_question(env):
    env.db.db["paper2_questions"].append(
        {"id": "q3", "subject": "Core Mathematics", "year": 2020, "question_number": 2, "sub_question": "a",
         "topic_id": "CM-03", "question_text": "Part (a) of the same question", "has_diagram": False,
         "diagram_url": None, "model_answer": "x", "marks": 2}
    )
    r = env.client.get("/api/v1/paper2/questions", params={"subject": "Core Mathematics", "topic_id": "CM-02"})
    # q1 (2020 Q2b) is on the topic; its sibling part q3 (2020 Q2a) must come with it, in a-then-b order.
    assert [q["id"] for q in r.json()] == ["q3", "q1"]
