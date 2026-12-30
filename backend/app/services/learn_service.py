"""Progress over time, bookmarks and question search."""
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List

from app.db.supabase_client import supabase_admin
from app.services.adaptive_engine import _parse_ts, _topic_fields
from app.services.bkt_engine import DEFAULT_P_INIT, update_bkt
from app.services.study_path_service import graded_answers_in_order, load_user_answers

QUESTION_LIMIT = 1000
SEARCH_LIMIT = 20


def study_streak(days: Iterable[date], today: date) -> int:
    """Days in a row with at least one answer. Today may still be empty without ending the streak."""
    active = set(days)
    current = today if today in active else today - timedelta(days=1)
    streak = 0
    while current in active:
        streak += 1
        current -= timedelta(days=1)
    return streak


def mastery_history(answers: List[Dict[str, Any]], topic_of: Dict[str, str]) -> Dict[str, List[Dict[str, Any]]]:
    """Replays graded answers through BKT and keeps each topic's mastery at the end of each study day."""
    mastery: Dict[str, float] = {}
    history: Dict[str, Dict[str, float]] = {}
    for answer in graded_answers_in_order(answers):
        topic = topic_of.get(str(answer["question_id"]))
        when = _parse_ts(answer.get("answered_at"))
        if topic is None or when is None:
            continue
        mastery[topic] = update_bkt(mastery.get(topic, DEFAULT_P_INIT), bool(answer["is_correct"]))
        history.setdefault(topic, {})[when.date().isoformat()] = round(mastery[topic] * 100, 1)
    return {t: [{"date": d, "mastery": m} for d, m in days.items()] for t, days in history.items()}


def get_progress(user_id: str, subject: str) -> Dict[str, Any]:
    questions = (
        supabase_admin.table("questions")
        .select("id, topic_id, canonical_topics(*)")
        .eq("subject", subject)
        .limit(QUESTION_LIMIT)
        .execute()
        .data
        or []
    )
    topic_of: Dict[str, str] = {}
    names: Dict[str, str] = {}
    for q in questions:
        code, name = _topic_fields(q)
        topic_of[str(q["id"])] = code
        names[code] = name

    answers = load_user_answers(user_id)
    history = mastery_history(answers, topic_of)
    topics = [
        {
            "topic_code": code,
            "topic_name": names[code],
            "mastery": history[code][-1]["mastery"] if code in history else round(DEFAULT_P_INIT * 100, 1),
            "history": history.get(code, []),
        }
        for code in names
    ]
    topics.sort(key=lambda t: (t["mastery"], t["topic_name"]))

    sessions = (
        supabase_admin.table("practice_sessions")
        .select("*")
        .eq("user_id", user_id)
        .eq("subject", subject)
        .eq("status", "completed")
        .order("completed_at", desc=True)
        .limit(10)
        .execute()
        .data
        or []
    )
    days = [w.date() for w in (_parse_ts(a.get("answered_at")) for a in answers) if w]
    return {
        "subject": subject,
        "streak_days": study_streak(days, datetime.now(timezone.utc).date()),
        "questions_answered": sum(
            1 for a in answers if str(a["question_id"]) in topic_of and a.get("is_correct") is not None
        ),
        "topics": topics,
        "recent_sessions": [
            {"mode": s.get("mode") or "adaptive", "score": s.get("score"), "completed_at": s.get("completed_at")}
            for s in sessions
        ],
    }


def _question_card(q: Dict[str, Any]) -> Dict[str, Any]:
    _, topic_name = _topic_fields(q)
    return {
        "id": str(q["id"]),
        "subject": q.get("subject"),
        "year": q.get("year"),
        "question_number": q.get("question_number"),
        "topic_name": topic_name,
        "question_text": q.get("question_text") or "",
        "diagram_url": q.get("diagram_url"),
        "options": [{"label": x.upper(), "text": q.get(f"option_{x}") or ""} for x in "abcd"],
        "correct_option": q.get("correct_option"),
        "explanation": q.get("explanation"),
    }


def search_questions(subject: str, text: str) -> List[Dict[str, Any]]:
    # Escape the wildcard characters so they are searched for as typed.
    safe = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = (
        supabase_admin.table("questions")
        .select("*, canonical_topics(*)")
        .eq("subject", subject)
        .ilike("question_text", f"%{safe}%")
        .order("year", desc=True)
        .limit(SEARCH_LIMIT)
        .execute()
        .data
        or []
    )
    return [_question_card(q) for q in rows]


def list_bookmarks(user_id: str) -> List[Dict[str, Any]]:
    rows = (
        supabase_admin.table("bookmarks")
        .select("created_at, questions(*, canonical_topics(*))")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    return [_question_card(r["questions"]) for r in rows if r.get("questions")]


def bookmark_ids(user_id: str) -> List[str]:
    rows = supabase_admin.table("bookmarks").select("question_id").eq("user_id", user_id).execute().data or []
    return [str(r["question_id"]) for r in rows]


def set_bookmark(user_id: str, question_id: str, saved: bool) -> None:
    table = supabase_admin.table("bookmarks")
    if saved:
        table.upsert({"user_id": user_id, "question_id": question_id}, on_conflict="user_id,question_id").execute()
    else:
        table.delete().eq("user_id", user_id).eq("question_id", question_id).execute()
