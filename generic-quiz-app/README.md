# Generic live quiz app template (v2.1, final)

These files are frozen. Do not edit them for a course. Each course run copies them into
`<STUDY_PACK_DIR>/<COURSE_CODE>_quiz_app/`, replaces the `{{...}}` tokens there, and deploys
that folder. Fix a bug only by saving a new template version and noting it here.

v2.4 (2026-12-19): the dashboard's Live quiz pulse page shows the correct answer by default, full width at the bottom. The Show/Hide filter and its `answer_view` column are removed. The app, tables and views are unchanged.

v2.3 (2026-12-19): `COURSE_CODE` is now `<TRACK>_<SHORT>` (for example `GENAI_DMAD`): 2 to 24 uppercase letters, digits or underscores (was 2 to 10 letters or digits). Old short codes such as `DMAD` stay valid. `load_questions.py` and `quiz_params.py` share one `CODE_PATTERN`; the default app name turns underscores into hyphens. The app, tables and views are unchanged.

Prompt 3 now only creates the schema and tables, loads the questions and generates the app folder; it does not run or deploy the app and does not create a dashboard. The files here are unchanged by that.

v2.2 (2026-12-19): added `quiz_parameters.template.json` and `quiz_params.py`; Prompt 3 now starts from a generated parameters file. The app, tables and views are unchanged.

v2.1 (2026-12-19): the dashboard template is simplified to two host-only pages, Leaderboard and Live quiz pulse. The Overview and My results pages, the Pre-vs-Post charts and the accuracy-vs-time chart were removed. The app, tables and views are unchanged from v2. The Wayground workbook template moved to the repo root, next to the prompts, because only Prompt 2 uses it. Used by Prompt 3 (`Prompt_3_Quiz_Schema_and_App_Folder.md`); the workbook template is used by Prompt 2.

| File | Purpose | Copied to the course folder as |
| --- | --- | --- |
| app.py | Flask quiz: host page `/host`, participant page `/`. Reads questions from Unity Catalog, writes sessions, attempts and answers back. No course values inside. | app.py (unchanged) |
| requirements.txt | Python packages for the app | requirements.txt (unchanged) |
| app.yaml.template | Start command and environment (course, tables, hosts, timers) | app.yaml (tokens replaced) |
| databricks.yml.template | Bundle that deploys the app with its SQL warehouse and table resources | databricks.yml (tokens replaced) |
| quiz_tables.sql | CREATE SCHEMA / CREATE TABLE IF NOT EXISTS for the four tables, plus five dashboard views | not copied; run once per catalog |
| quiz_dashboard.template.json | AI/BI dashboard, host only: Leaderboard and Live quiz pulse | not used by Prompt 3; kept for a later dashboard step |
| quiz_parameters.template.json | Run-parameters template. Prompt 3 copies it to `<COURSE_CODE>_quiz_parameters.json` next to the workbooks, fills it in, and records results in it | not copied; the filled copy lives in `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/` |
| quiz_params.py | Helper: `build_parameters`, `load_parameters`, `check_inputs`, `render`, `save_outputs` | not copied; used from a notebook |
| load_questions.py | Loads a Wayground workbook into `quiz_questions` for one course and assessment | not copied; used from a notebook |

Course material (infographic and summary page from Prompt 1, Pre and Post workbooks from Prompt 2) goes to `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/`,
next to the app folder `<COURSE_CODE>_quiz_app/` and the dashboard.

## Tables (`<catalog>.quiz_app`, shared by all courses)

* `quiz_questions`: question master table. `assessment` is `pre` or `post`; `course_code` separates courses.
* `quiz_sessions`: one row per live session (assessment, host, question count, timer, start and end).
* `quiz_attempts`: participant results, one row per participant per session (score, correct, answered).
* `quiz_responses`: one row per answer (participant name, selected and correct option, points, response time).
* `quiz_sessions.current_*` columns: the question on screen now (text, four options, correct option), updated by the app on Next.
* Views for the dashboard: `v_quiz_attempts`, `v_quiz_participants`, `v_quiz_responses`, `v_quiz_live`, `v_quiz_live_question` (question on screen in the latest session of each course).

## Tokens

`{{COURSE_TITLE}}`, `{{COURSE_CODE}}`, `{{QUIZ_CATALOG}}`, `{{QUIZ_SCHEMA}}`, `{{HOST_EMAILS}}`,
`{{TIMER_OPTIONS}}`, `{{DEFAULT_TIMER}}`, `{{QUESTIONS_PER_BANK}}`, `{{APP_NAME}}`, `{{WAREHOUSE_ID}}`.
After replacement no `{{` may remain in the course folder. The dashboard template uses only
`{{COURSE_CODE}}`, `{{QUIZ_CATALOG}}` and `{{QUIZ_SCHEMA}}`.

## Who can see what

* Participants use only the app page `/` to take the quiz.
* The host page `/host`, every `/api/host/*` call and the results dashboard are for hosts only. The app allows host access only to the emails in `HOST_EMAILS`; if it is empty nobody is a host (fails closed). Share the dashboard only with those emails.

## Dashboard

Two pages for hosts only, both filtered to one `COURSE_CODE`:
* Leaderboard: top 10 Pre, top 10 Post, top 5 overall (Pre + Post points).
* Live quiz pulse: only the question on screen now; a table with the four option texts as four columns (first row, with how many picked each) and the names of the participants who picked each option under it; at the bottom, the correct answer text for the question on screen, always shown (there is no Show/Hide filter).

Participants have no results page and no dashboard access. The dashboard does not update by itself; hosts press Refresh.
"Top 5 overall" adds Pre and Post points by the name typed at joining (case and extra spaces ignored), so
participants must type the same name in both sessions.

## Behaviour

* The host picks Pre or Post, the number of questions (1 to the bank size, default `QUESTIONS_PER_BANK`)
  and the timer (`TIMER_OPTIONS`, default `DEFAULT_TIMER`) before opening a session.
* Questions are drawn keeping the bank's Easy/Medium/Hard proportions and asked Easy to Hard.
* Points: 500 + up to 500 for speed when correct, 0 otherwise.
* Writes run on a background thread with three retries; the host page warns if a write fails.
* Live state is held in memory by one gunicorn worker: restarting the app ends the open session.
  Results already written stay in the tables.

Tested on 2026-12-18 against `labuser17283741_1797621344.quiz_app` with a simulated 5-question
session (2 participants): 1 session, 2 attempt and 8 response rows written as expected.
