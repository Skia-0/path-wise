# Paper 2 self-assessment with AI worked solutions

Branch: `feature/paper2-ai-solutions`

Students answer Paper 2 questions on paper, then reveal a step-by-step worked solution
(expanded once from the stored `model_answer`, then cached in `ai_content_cache`) and mark themselves.
Self-marks are logged to `app_events` (`paper2_self_mark`); they do NOT change BKT mastery.

## Run locally
1. Backend: `cd backend`, activate the venv, `uvicorn app.main:app --reload`
2. Frontend: `cd frontend`, `npm run dev`, then open Dashboard -> "Paper 2 Practice".

## Pre-generate every solution (do this once, before testing with students)
    cd backend
    python -m scripts.generate_paper2_solutions
Writes `paper2_review.csv`. Check every DISAGREES / NO-AI row by hand. Safe to re-run: cached rows are skipped.

## Endpoints (all need the login token)
- GET  /api/v1/paper2/meta?subject=
- GET  /api/v1/paper2/questions?subject=&topic_id=&year=&limit=
- GET  /api/v1/paper2/solution/{question_id}
- POST /api/v1/paper2/self-mark, /api/v1/paper2/report-solution
