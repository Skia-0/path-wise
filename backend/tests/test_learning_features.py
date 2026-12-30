"""
Tests for practice modes, progress, bookmarks, reports, passwords and the research export.

Supabase is replaced by an in-memory fake, so these run offline.
"""
import io
import sys
import types
import zipfile
from datetime import date, datetime, timedelta, timezone

import pytest

MATHS = "Core Mathematics"
QID = "00000000-0000-0000-0000-0000000000%02d"


class _Query:
    def __init__(self, db, table):
        self.db, self.table, self.tests, self.action, self.values = db, table, [], "select", None
        self.window, self.sort = slice(None), None

    def select(self, *_a, **_k):
        return self

    def insert(self, values):
        self.action, self.values = "insert", values
        return self

    def upsert(self, values, on_conflict=None):
        self.action, self.values = "upsert", values
        return self

    def update(self, values):
        self.action, self.values = "update", values
        return self

    def delete(self):
        self.action = "delete"
        return self

    def eq(self, col, val):
        self.tests.append(lambda r: r.get(col) == val)
        return self

    def in_(self, col, vals):
        self.tests.append(lambda r: r.get(col) in vals)
        return self

    def order(self, *_a, **_k):
        return self

    def limit(self, n):
        self.window = slice(0, n)
        return self

    def range(self, start, end):
        self.window = slice(start, end + 1)
        return self

    def execute(self):
        rows = self.db.setdefault(self.table, [])
        if self.action in ("insert", "upsert"):
            row = {"id": f"{self.table}-{len(rows)}", **self.values}
            if self.action == "insert" or self.values not in [{k: v for k, v in r.items() if k != "id"} for r in rows]:
                rows.append(row)
            return types.SimpleNamespace(data=[row])
        hits = [r for r in rows if all(t(r) for t in self.tests)][self.window]
        if self.action == "delete":
            self.db[self.table] = [r for r in rows if r not in hits]
        elif self.action == "update":
            for r in hits:
                r.update(self.values)
        return types.SimpleNamespace(data=hits)


@pytest.fixture()
def env(monkeypatch):
    db = {
        "questions": [
            {"id": QID % i, "subject": MATHS, "year": 2020, "question_number": i, "topic_id": f"T{i % 3}",
             "canonical_topics": {"id": f"T{i % 3}", "topic_name": f"Topic {i % 3}"}, "question_text": f"Question {i}",
             "option_a": "right", "option_b": "b", "option_c": "c", "option_d": "d", "correct_option": "A"}
            for i in range(60)
        ],
        "user_subjects": [{"user_id": "u1", "subject": MATHS, "current_tier": "Intermediate", "diagnostic_completed": True}],
    }
    password = {"u1": "Right1!x"}

    def sign_in(creds):
        if creds["password"] != password["u1"]:
            raise ValueError("Invalid login credentials")
        return types.SimpleNamespace(user=types.SimpleNamespace(id="u1"))

    def get_user(token):
        if token != "good-link":
            raise ValueError("expired")
        return types.SimpleNamespace(user=types.SimpleNamespace(id="u1"))

    emails = []
    auth = types.SimpleNamespace(
        sign_in_with_password=sign_in,
        get_user=get_user,
        reset_password_for_email=lambda email, options: emails.append(email),
        admin=types.SimpleNamespace(update_user_by_id=lambda uid, v: password.update({uid: v["password"]})),
    )
    fake = types.SimpleNamespace(table=lambda name: _Query(db, name), auth=auth)
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY", "JWT_SECRET"):
        monkeypatch.setenv(k, "test-value")
    monkeypatch.delenv("RESEARCHER_USER_IDS", raising=False)
    stub = types.ModuleType("supabase")
    stub.create_client = lambda *a: fake
    stub.Client = object
    stub.ClientOptions = lambda **kwargs: kwargs
    monkeypatch.setitem(sys.modules, "supabase", stub)
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        monkeypatch.delitem(sys.modules, name, raising=False)

    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import auth_service, learn_service

    token = auth_service.create_access_token("u1", "ama.test@gmail.com", "Ama")
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    return types.SimpleNamespace(client=client, db=db, password=password, emails=emails, learn=learn_service)


def _start(env, mode):
    return env.client.post("/api/v1/practice/start", json={"subject": MATHS, "mode": mode})


def _submit(env, session, right):
    """Answers every question, correctly or not. The right option text is always 'right'."""
    answers = []
    for q in session["questions"]:
        label = next(o["label"] for o in q["options"] if (o["text"] == "right") == right)
        answers.append({"question_id": q["id"], "selected_option": label})
    r = env.client.post("/api/v1/practice/submit", json={"session_id": session["session_id"], "answers": answers})
    assert r.status_code == 200, r.text
    return r.json()


def test_mock_has_fifty_questions_and_the_waec_time(env):
    body = _start(env, "mock").json()
    assert (body["mode"], body["total_questions"]) == ("mock", 50)
    assert 5395 <= body["seconds_left"] <= 5400
    assert len({q["id"] for q in body["questions"]}) == 50


def test_mock_clock_keeps_running_when_the_student_leaves(env):
    first = _start(env, "mock").json()
    env.db["practice_sessions"][0]["started_at"] = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    again = _start(env, "mock").json()
    assert again["session_id"] == first["session_id"]
    assert 3590 <= again["seconds_left"] <= 3600


def test_each_mode_keeps_its_own_open_session(env):
    adaptive, mock = _start(env, "adaptive").json(), _start(env, "mock").json()
    assert adaptive["session_id"] != mock["session_id"]
    assert adaptive["seconds_left"] is None
    assert _start(env, "adaptive").json()["session_id"] == adaptive["session_id"]


def test_adaptive_insert_works_before_the_migration(env):
    _start(env, "adaptive")
    assert "mode" not in env.db["practice_sessions"][0]


def test_only_adaptive_practice_changes_the_tier(env):
    result = _submit(env, _start(env, "mock").json(), right=True)
    assert (result["score"], result["new_tier"]) == (100.0, "Intermediate")
    assert env.db["user_subjects"][0]["current_tier"] == "Intermediate"
    result = _submit(env, _start(env, "adaptive").json(), right=True)
    assert result["new_tier"] == env.db["user_subjects"][0]["current_tier"] == "Advanced"


def test_retry_needs_a_wrong_answer_and_drops_corrected_ones(env):
    assert _start(env, "retry").status_code == 400
    wrong = _submit(env, _start(env, "adaptive").json(), right=False)
    wrong_ids = {q["question_id"] for q in wrong["question_reviews"]}
    retry = _start(env, "retry").json()
    assert {q["id"] for q in retry["questions"]} == wrong_ids
    _submit(env, retry, right=True)
    assert _start(env, "retry").status_code == 400


def test_streak_counts_back_from_today_or_yesterday(env):
    today = date(2026, 12, 30)
    days = [date(2026, 12, 29), date(2026, 12, 28), date(2026, 12, 26)]
    assert env.learn.study_streak(days, today) == 2
    assert env.learn.study_streak(days + [today], today) == 3
    assert env.learn.study_streak([date(2026, 12, 27)], today) == 0


def test_progress_ends_at_the_same_mastery_as_the_study_path(env):
    _submit(env, _start(env, "adaptive").json(), right=True)
    progress = env.client.get("/api/v1/learn/progress", params={"subject": MATHS}).json()
    path = env.client.get(f"/api/v1/studypath/{MATHS}").json()
    assert progress["questions_answered"] == 20 and progress["streak_days"] == 1
    assert {t["topic_code"]: t["mastery"] for t in progress["topics"]} == {
        t["topic_code"]: t["percentage"] for t in path["all_topics"]
    }


def test_bookmarks_can_be_added_twice_and_removed(env):
    for _ in range(2):
        env.client.post("/api/v1/learn/bookmarks", json={"question_id": QID % 5, "saved": True})
    assert env.client.get("/api/v1/learn/bookmarks/ids").json() == [QID % 5]
    env.client.post("/api/v1/learn/bookmarks", json={"question_id": QID % 5, "saved": False})
    assert env.client.get("/api/v1/learn/bookmarks/ids").json() == []


def test_report_is_stored_with_its_reason(env):
    r = env.client.post("/api/v1/learn/report", json={"question_id": QID % 5, "reason": "wrong_answer", "note": " B "})
    assert r.status_code == 200
    event = env.db["app_events"][0]
    assert event["event_type"] == "question_reported"
    assert event["metadata"] == {"question_id": QID % 5, "reason": "wrong_answer", "note": "B"}


def test_change_password_checks_the_current_one_and_the_rules(env):
    url = "/api/v1/auth/change-password"
    assert env.client.post(url, json={"current_password": "bad", "new_password": "NewPass1!"}).status_code == 403
    assert env.client.post(url, json={"current_password": "Right1!x", "new_password": "weak"}).status_code == 422
    assert env.password["u1"] == "Right1!x"
    assert env.client.post(url, json={"current_password": "Right1!x", "new_password": "NewPass1!"}).status_code == 200
    assert env.password["u1"] == "NewPass1!"


def test_password_reset_by_email(env):
    assert env.client.post("/api/v1/auth/forgot-password", json={"email": "ama.test@gmail.com"}).json() == {"status": "ok"}
    assert env.emails == ["ama.test@gmail.com"]
    url = "/api/v1/auth/reset-password"
    assert env.client.post(url, json={"access_token": "old", "new_password": "NewPass1!"}).status_code == 400
    assert env.client.post(url, json={"access_token": "good-link", "new_password": "NewPass1!"}).status_code == 200
    assert env.password["u1"] == "NewPass1!"


def test_export_is_for_the_researcher_only(env, monkeypatch):
    env.db["sus_responses"] = [{"id": i, "user_id": "u1", "feedback": "=1+1"} for i in range(1500)]
    assert env.client.get("/api/v1/research/export").status_code == 403
    monkeypatch.setenv("RESEARCHER_USER_IDS", "someone-else, u1")
    r = env.client.get("/api/v1/research/export")
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        lines = z.read("sus_responses.csv").decode("utf-8-sig").splitlines()
    assert len(lines) == 1501  # more than one page, plus the header
    assert lines[1].endswith("'=1+1")


@pytest.mark.parametrize("path", ["/learn/progress?subject=Core Mathematics", "/learn/bookmarks", "/research/export"])
def test_new_routes_require_login(env, path):
    assert env.client.get(f"/api/v1{path}", headers={"Authorization": ""}).status_code in (401, 403)
