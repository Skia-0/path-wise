# Path-Wise

An adaptive study tutor for the WASSCE (West African Senior School Certificate Examination),
covering Core Mathematics and Elective Physics. It is built on real past questions and uses
Bayesian Knowledge Tracing (BKT) to estimate mastery for each topic.

## What is in the repo

| Folder | Contents |
|---|---|
| `backend/` | FastAPI API: auth, diagnostic, practice, study path, Paper 2 practice, AI notes and feedback |
| `frontend/` | React + Vite single-page app |
| `db/imports/` | SQL files that load past questions (Paper 1 MCQs and Paper 2 questions) into Supabase |
| `backend/scripts/` | Simulation and data-check scripts |
| `PAPER2_SETUP.md` | Paper 2 setup notes |
| `db/SCHEMA.md` | Database tables and columns used by the code |

## Requirements

- Python 3 (the backend was tested with Python 3.15)
- Node.js (a current LTS release; the frontend was built with Vite 8)
- A Supabase project (Postgres and Auth)
- Optional: at least one AI provider key (Gemini, Groq or OpenRouter). Without one, the app
  uses stored reference answers instead of generated feedback.

## Backend setup

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in the values
uvicorn app.main:app --reload
```

The API runs at http://localhost:8000. Interactive docs are at http://localhost:8000/docs.

## Frontend setup

```bash
cd frontend
npm install
cp .env.example .env.local  # then check VITE_API_BASE_URL
npm run dev
```

Open http://localhost:5173.

## Loading the questions

Run the files in `db/imports/` once in the Supabase SQL editor. Each file is a single
transaction (`BEGIN` ... `COMMIT`) and inserts Paper 1 MCQs into `questions` and Paper 2 items
into `paper2_questions`.

Re-running a file is only safe for `physics_2010`, `physics_2011` and `physics_2012`, which use `ON CONFLICT ... DO UPDATE`. The other files use plain `INSERT`, so run each of those once, or you will get duplicate rows.

## Tests

```bash
cd backend
python -m pytest tests
```

The tests use in-memory fakes for Supabase and the AI providers, so they run without a network
connection or a `.env` file.

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

## Simulation study

```bash
cd backend
python -m scripts.simulate_bkt
```

This runs BKT on synthetic learners only. It checks the model against a simple baseline and
does not provide evidence about real students. Results are written to `simulation_results.md`.

## Known limitations

- Mastery is recalculated from answers each time, so the numbers change when the engine changes.
- Rate limits are per IP address, so students behind one school network share a limit.
- Some frontend pages load data on mount with a documented lint suppression, since the lint rule
  flags that pattern even when it is safe here.
