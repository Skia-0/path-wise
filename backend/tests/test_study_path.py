"""
Regression tests for study-path mastery:
- answers are applied in the order they were given, not the order the database returns them
- autosaved answers that are not graded yet (is_correct is None) are ignored, not counted as wrong
"""
import sys
import types

import pytest

from app.services.bkt_engine import sequence_bkt


class _Query:
    def __init__(self, tables, name):
        self.rows = list(tables.get(name, []))
        self.filters = []
        self.window = slice(None)

    def select(self, *_a, **_k):
        return self

    def eq(self, col, val):
        self.filters.append(lambda r, c=col, v=val: str(r.get(c)) == str(v))
        return self

    def in_(self, col, vals):
        allowed = {str(v) for v in vals}
        self.filters.append(lambda r, c=col: str(r.get(c)) in allowed)
        return self

    def order(self, *_a, **_k):
        return self

    def range(self, start, end):
        self.window = slice(start, end + 1)
        return self

    def execute(self):
        rows = [r for r in self.rows if all(f(r) for f in self.filters)][self.window]
        return types.SimpleNamespace(data=rows)


class _FakeDB:
    def __init__(self, answers):
        self.tables = {
            "questions": [
                {"id": "q1", "topic_id": "T1", "subject": "Core Mathematics",
                 "canonical_topics": {"id": "T1", "topic_name": "Algebra"}},
                {"id": "q2", "topic_id": "T1", "subject": "Core Mathematics",
                 "canonical_topics": {"id": "T1", "topic_name": "Algebra"}},
            ],
            "attempt_answers": answers,
        }

    def table(self, name):
        return _Query(self.tables, name)


ANSWERS = [
    # Stored out of order on purpose: the wrong answer was given second, the right answer first.
    {"user_id": "u1", "question_id": "q1", "is_correct": False, "answered_at": "2026-01-02T10:00:00+00:00"},
    {"user_id": "u1", "question_id": "q2", "is_correct": True, "answered_at": "2026-01-01T10:00:00+00:00"},
    # Autosaved, not graded yet: must be ignored.
    {"user_id": "u1", "question_id": "q2", "is_correct": None, "answered_at": "2026-01-03T10:00:00+00:00"},
]


@pytest.fixture()
def study_path(monkeypatch):
    fake = _FakeDB(ANSWERS)
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"):
        monkeypatch.setenv(k, "test-value")
    stub = types.ModuleType("supabase")
    stub.create_client = lambda url, key: fake
    stub.Client = object
    monkeypatch.setitem(sys.modules, "supabase", stub)
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        monkeypatch.delitem(sys.modules, name, raising=False)

    from app.services import study_path_service
    return study_path_service


def test_graded_answers_are_sorted_by_time_and_ungraded_are_dropped(study_path):
    shuffled = [
        {"question_id": "a", "is_correct": False, "answered_at": "2026-01-02T10:00:00+00:00"},
        {"question_id": "b", "is_correct": None, "answered_at": "2026-01-01T09:00:00+00:00"},
        {"question_id": "c", "is_correct": True, "answered_at": "2026-01-01T10:00:00+00:00"},
    ]
    ordered = study_path.graded_answers_in_order(shuffled)
    assert [a["question_id"] for a in ordered] == ["c", "a"]


def test_missing_timestamp_sorts_first_instead_of_crashing(study_path):
    rows = [
        {"question_id": "a", "is_correct": True, "answered_at": "2026-01-02T10:00:00+00:00"},
        {"question_id": "b", "is_correct": True, "answered_at": None},
    ]
    assert [a["question_id"] for a in study_path.graded_answers_in_order(rows)] == ["b", "a"]


def test_mastery_follows_answer_order_and_skips_ungraded(study_path):
    result = study_path.get_study_path("u1", "Core Mathematics")
    topic = result["all_topics"][0]

    # Correct first, then wrong. The ungraded autosave is ignored.
    expected = round(sequence_bkt([True, False]) * 100, 1)
    reversed_order = round(sequence_bkt([False, True]) * 100, 1)
    assert expected != reversed_order, "test is only meaningful if order changes the result"

    assert topic["percentage"] == expected
    assert topic["total_count"] == 2
    assert topic["correct_count"] == 1
