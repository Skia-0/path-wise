# Database schema

This describes the Supabase (Postgres) tables the code reads and writes. It was reconstructed from
the backend code and the SQL files in `db/imports/`. It is not an export of the live database, so
check it against the Supabase project (Table Editor, or `information_schema`) before relying on
exact types. Columns marked _(inferred)_ are used by the code but not seen in an import file.

Row-level security is not defined in this repo. The backend uses the service role key, which
bypasses RLS, so any table exposed to the browser directly needs its own policies.

## Question bank

**questions** (Paper 1 MCQs)
`id`, `subject`, `year`, `paper`, `question_number`, `topic_id` (-> canonical_topics.id),
`question_text`, `has_diagram`, `diagram_url`, `option_a`, `option_b`, `option_c`, `option_d`,
`correct_option` (A-D), `explanation`, `difficulty` (easy | medium | hard), `needs_review` (boolean).
_Optional:_ `solution` (read by practice review if present) _(inferred)_.

**paper2_questions** (Paper 2 structured questions)
`id`, `subject`, `year`, `question_number`, `sub_question`, `topic_id`, `question_text`,
`has_diagram`, `diagram_url`, `model_answer`, `marks`.

**canonical_topics**
`id`, `topic_name`, `description`, `subject` _(inferred)_.

## Users and progress

**user_subjects** — one row per student per subject
`user_id`, `subject`, `current_tier` (Beginner | Intermediate | Advanced), `diagnostic_completed`,
`archived`, `updated_at`.

**diagnostic_attempts**
`id`, `user_id`, `subject`, `question_ids` (array), `shuffled_options` (json: question id -> label map),
`status` (in_progress | completed | expired), `expires_at`, `score`, `assigned_tier`, `completed_at`.

**practice_sessions**
`id`, `user_id`, `subject`, `question_ids` (array), `shuffled_options` (json), `target_tier`,
`status` (in_progress | completed), `mode` (adaptive | mock | retry), `score`, `completed_at`, `questions_attempted`, `questions_correct`,
`accuracy` (percentage of attempted questions that were correct; "I don't know" is not an attempt).

**attempt_answers** — one row per student, attempt and question
`id`, `user_id`, `attempt_id` (diagnostic attempt or practice session id), `question_id`,
`selected_answer` (A-E), `is_correct` (NULL until graded on submit), `answered_at`.

**seen_questions**
`user_id`, `question_id`, `subject`. Used to avoid repeating questions.

**bookmarks**
`user_id`, `question_id` (-> questions.id), `created_at`. Rows go when the user or question is deleted.

## Feedback and events

**sus_responses** — usability survey
`id`, `user_id`, `q1` to `q10`, `sus_score`, `feedback`, `created_at`.

**app_events** — event log (self-marks, reports, survey submissions)
`id`, `user_id`, `event_type`, `metadata` (json), `created_at` _(inferred)_.

## AI cache

**ai_content_cache** — stores AI output so the same request is not paid for twice
`cache_key` (primary key), `content_type`, `payload` (json), `provider`, `created_at`.
Keys look like `notes:<subject>:<topic>`, `eval:<question id>:<answer hash>`, `p2sol:<question id>`.

A check constraint limits `content_type`. Since 28 December 2026 it also allows `paper2_solution`.
