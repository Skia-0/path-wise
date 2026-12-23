"""
Pre-generate and cache worked solutions for every Paper 2 question, so students never wait on the AI.

Run from the backend folder (venv active, .env filled in):
    python -m scripts.generate_paper2_solutions
    python -m scripts.generate_paper2_solutions "Core Mathematics"

Prints a review list: every question where the AI's answer disagrees with the stored
reference answer, or where no AI provider answered. Check those by hand before students use them.
Already-cached questions are skipped quickly, so the script is safe to re-run.
"""
import csv
import sys
import time

from app.services import paper2_service
from app.db.supabase_client import get_supabase_client
from app.services.rag_evaluator import PAPER2_QUESTIONS_TABLE, _cache_get


def main() -> None:
    subject = sys.argv[1] if len(sys.argv) > 1 else None
    supabase = get_supabase_client()
    query = supabase.table(PAPER2_QUESTIONS_TABLE).select("id, subject, year, question_number, sub_question")
    if subject:
        query = query.eq("subject", subject)
    rows = query.execute().data or []
    print(f"{len(rows)} Paper 2 questions to process.")

    report = []
    misses_in_a_row = 0
    for i, r in enumerate(rows, 1):
        qid = str(r["id"])
        label = f"{r.get('subject')} {r.get('year')} Q{r.get('question_number')}{r.get('sub_question') or ''}"
        was_cached = _cache_get(supabase, paper2_service._solution_cache_key(qid)) is not None
        sol = paper2_service.get_solution(qid)
        ai = bool(sol and sol.is_ai_generated)
        agrees = bool(sol and sol.agrees_with_reference)
        status = "cached" if was_cached else ("ok" if ai and agrees else ("DISAGREES" if ai else "NO-AI"))
        print(f"[{i}/{len(rows)}] {label}: {status}")
        report.append({"id": qid, "question": label, "status": status})
        misses_in_a_row = misses_in_a_row + 1 if status == "NO-AI" else 0
        if misses_in_a_row >= 3:
            print(
                "\nStopping: 3 questions in a row got no AI answer. Check GEMINI_API_KEY (or GROQ_API_KEY / "
                "OPENROUTER_API_KEY) in backend/.env, restart, and run the script again. Nothing bad was cached."
            )
            break
        if not was_cached:
            time.sleep(4)  # stay under free-tier rate limits

    with open("paper2_review.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "question", "status"])
        w.writeheader()
        w.writerows(report)

    bad = [x for x in report if x["status"] in ("DISAGREES", "NO-AI")]
    print(f"\nDone. {len(bad)} need review (see paper2_review.csv):")
    for x in bad:
        print(f"  {x['status']}: {x['question']}")


if __name__ == "__main__":
    main()
