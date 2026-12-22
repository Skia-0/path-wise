"""
Paper 2 self-assessment service.

Students answer Paper 2 questions on paper, then reveal a step-by-step worked
solution and compare it with their own working. Solutions are expanded ONCE
from the stored `model_answer` by an LLM and cached in `ai_content_cache`, so
students never trigger a live AI call after pre-generation.
"""
import json
import logging
import random
from typing import Any, Dict, List, Optional

from app.db.supabase_client import get_supabase_client
from app.models.paper2 import (
    Paper2Meta,
    Paper2Question,
    Paper2Solution,
    Paper2SolutionStep,
    Paper2TopicOption,
)
from app.services.llm_client import generate_with_fallback
from app.services.rag_evaluator import (
    CANONICAL_TOPICS_TABLE,
    PAPER2_QUESTIONS_TABLE,
    _cache_get,
    _cache_set,
    _parse_json_response,
)

logger = logging.getLogger("pathwise")

QUESTION_COLUMNS = (
    "id, subject, year, question_number, sub_question, topic_id, "
    "question_text, has_diagram, diagram_url, marks"
)
SOLUTION_CACHE_TYPE = "paper2_solution"


def _solution_cache_key(question_id: str) -> str:
    return f"p2sol:{question_id}"


def _topic_name_map(supabase) -> Dict[str, str]:
    """Maps canonical topic id -> topic name. Returns {} if the lookup fails."""
    try:
        rows = supabase.table(CANONICAL_TOPICS_TABLE).select("*").execute().data or []
        return {str(r.get("id")): (r.get("topic_name") or "General") for r in rows}
    except Exception as e:
        logger.warning(f"Could not load canonical topics for paper 2: {e}")
        return {}


def _to_question(row: Dict[str, Any], names: Dict[str, str]) -> Paper2Question:
    tid = str(row.get("topic_id")) if row.get("topic_id") is not None else None
    return Paper2Question(
        id=str(row["id"]),
        subject=row.get("subject") or "",
        year=row.get("year"),
        question_number=row.get("question_number"),
        sub_question=row.get("sub_question"),
        topic_id=tid,
        topic_name=names.get(tid or "", "General"),
        question_text=row.get("question_text") or "",
        has_diagram=bool(row.get("has_diagram")),
        diagram_url=row.get("diagram_url"),
        marks=float(row["marks"]) if row.get("marks") is not None else None,
    )


def get_meta(subject: str) -> Paper2Meta:
    supabase = get_supabase_client()
    rows = (
        supabase.table(PAPER2_QUESTIONS_TABLE)
        .select("topic_id, year")
        .eq("subject", subject)
        .execute()
        .data
        or []
    )
    names = _topic_name_map(supabase)
    counts: Dict[str, int] = {}
    years = set()
    for r in rows:
        if r.get("topic_id") is not None:
            tid = str(r["topic_id"])
            counts[tid] = counts.get(tid, 0) + 1
        if r.get("year") is not None:
            years.add(int(r["year"]))
    topics = [
        Paper2TopicOption(id=tid, name=names.get(tid, tid), count=n)
        for tid, n in counts.items()
    ]
    topics.sort(key=lambda t: t.name)
    return Paper2Meta(subject=subject, topics=topics, years=sorted(years, reverse=True))


def get_questions(
    subject: str,
    topic_id: Optional[str],
    year: Optional[int],
    limit: int,
) -> List[Paper2Question]:
    """
    Questions are returned as whole parent questions (all parts a, b, c...), because a later part
    often depends on an earlier one.

    Topic mode: `limit` random parent questions that have at least one part on the topic.
    Year mode: every question of that year's Paper 2, in paper order.
    No filter: `limit` random parent questions from the subject.
    """
    supabase = get_supabase_client()
    query = supabase.table(PAPER2_QUESTIONS_TABLE).select(QUESTION_COLUMNS).eq("subject", subject)
    if year:
        query = query.eq("year", year)
    rows = query.execute().data or []
    names = _topic_name_map(supabase)

    groups: Dict[Any, List[Dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault((r.get("year") or 0, r.get("question_number") or 0), []).append(r)

    keys = list(groups.keys())
    if topic_id:
        keys = [k for k in keys if any(str(r.get("topic_id")) == str(topic_id) for r in groups[k])]
    if not (year and not topic_id):
        random.shuffle(keys)
        keys = keys[:limit]
    keys.sort()

    result: List[Paper2Question] = []
    for k in keys:
        parts = sorted(groups[k], key=lambda r: str(r.get("sub_question") or ""))
        result.extend(_to_question(r, names) for r in parts)
    return result


def _build_prompt(row: Dict[str, Any]) -> str:
    return f"""
You are an expert WASSCE {row.get('subject')} Chief Examiner writing a worked solution for students.

QUESTION (Paper 2, part {row.get('sub_question') or ''}, {row.get('marks') or '?'} marks):
{row.get('question_text')}

OFFICIAL REFERENCE ANSWER (condensed, may be terse):
{row.get('model_answer')}

TASK:
1. Solve the question yourself, independently, step by step.
2. Compare your final answer with the reference answer. Set "agrees_with_reference" to true only if the final values (and units, where relevant) match. If they differ, still show YOUR working and set it to false.
3. Write the solution the way a WAEC candidate should present it for full marks: state the formula, substitute, simplify, give the answer with units and the required accuracy.
4. If the question refers to a diagram you cannot see, use only the information given in the question text and the reference answer, and do not invent values.

Return valid JSON ONLY, with no markdown or code fences:
{{
  "final_answer": "the final answer with units",
  "steps": [{{"title": "Short step title", "working": "The working for this step, one line per calculation"}}],
  "key_formulae": ["formula or law used"],
  "common_mistake": "one common mistake students make on this question",
  "agrees_with_reference": true
}}
Use plain text with Unicode maths symbols (², √, ×, ÷, ≤, π, θ). Do not use LaTeX.
"""


def _parse_solution(question_id: str, raw: str, reference: str) -> Paper2Solution:
    data = _parse_json_response(raw)
    steps = [
        Paper2SolutionStep(title=str(s.get("title", "")).strip() or "Step", working=str(s.get("working", "")).strip())
        for s in (data.get("steps") or [])
        if isinstance(s, dict)
    ]
    if not steps:
        raise ValueError("AI solution had no steps.")
    return Paper2Solution(
        question_id=question_id,
        final_answer=str(data.get("final_answer", "")).strip(),
        steps=steps,
        key_formulae=[str(x) for x in (data.get("key_formulae") or [])],
        common_mistake=str(data.get("common_mistake", "")).strip(),
        reference_answer=reference,
        agrees_with_reference=bool(data.get("agrees_with_reference", True)),
        is_ai_generated=True,
    )


def _reference_only(question_id: str, reference: str) -> Paper2Solution:
    """Fallback when no AI provider is available: show the stored reference answer."""
    return Paper2Solution(
        question_id=question_id,
        final_answer="See the reference answer below.",
        steps=[Paper2SolutionStep(title="Reference answer", working=reference or "No reference answer stored.")],
        reference_answer=reference,
        agrees_with_reference=True,
        is_ai_generated=False,
    )


def get_solution(question_id: str, allow_generate: bool = True) -> Optional[Paper2Solution]:
    """Returns the cached solution, generating and caching it on first request."""
    supabase = get_supabase_client()
    key = _solution_cache_key(question_id)

    cached = _cache_get(supabase, key)
    if cached:
        try:
            return Paper2Solution(**cached)
        except Exception as e:
            logger.warning(f"Unreadable cached paper2 solution {question_id}, regenerating: {e}")

    resp = supabase.table(PAPER2_QUESTIONS_TABLE).select("*").eq("id", question_id).limit(1).execute()
    if not resp.data:
        return None
    row = resp.data[0]
    reference = row.get("model_answer") or ""

    if not allow_generate:
        return None

    raw, provider = generate_with_fallback(_build_prompt(row))
    if raw:
        try:
            solution = _parse_solution(question_id, raw, reference)
            _cache_set(supabase, key, SOLUTION_CACHE_TYPE, solution.model_dump(), provider)
            return solution
        except Exception as e:
            logger.warning(f"Paper2 solution parse error from {provider} for {question_id}: {e}")

    # Not cached on purpose, so the next request retries the AI.
    return _reference_only(question_id, reference)


def pregenerate_all(subject: Optional[str] = None) -> List[Dict[str, Any]]:
    """Generates and caches solutions for every question. Returns a report row per question."""
    supabase = get_supabase_client()
    query = supabase.table(PAPER2_QUESTIONS_TABLE).select("id, subject, year, question_number, sub_question")
    if subject:
        query = query.eq("subject", subject)
    rows = query.execute().data or []
    report = []
    for r in rows:
        sol = get_solution(str(r["id"]))
        report.append(
            {
                "id": r["id"],
                "subject": r.get("subject"),
                "year": r.get("year"),
                "q": f"{r.get('question_number')}{r.get('sub_question') or ''}",
                "ai": bool(sol and sol.is_ai_generated),
                "agrees": bool(sol and sol.agrees_with_reference),
            }
        )
    return report
