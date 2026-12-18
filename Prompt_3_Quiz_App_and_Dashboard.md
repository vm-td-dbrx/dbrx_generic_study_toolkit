# PROMPT 3: Quiz Schema, Live Quiz App and Host Dashboard (course agnostic)

Takes the Pre and Post workbooks made by Prompt 2, creates the quiz schema and tables, loads the questions, generates and deploys the live quiz app from the template folder, and creates a simple host-only dashboard. Nothing in this prompt is specific to one course: every course value comes from the run parameters or from the workbooks.

> Study pack prompts: **1** infographic and summary | **2** Pre and Post question workbooks | **3** quiz schema, app and dashboard (this file) | **4** cleanup.

---

## 0. RUN PARAMETERS

| Parameter | Description | Default / example |
|---|---|---|
| `COURSE_CODE` | Uppercase code used in the workbook names and in every table row | `SMMV` |
| `COURSE_TITLE` | Course title shown in the app | `<Course Title>` |
| `REPO_ROOT` | This Git folder | `/Workspace/Users/<user>/dbrx_study_pack` |
| `APP_TEMPLATE` | The quiz template folder (read only, never edited) | `<REPO_ROOT>/generic-quiz-app/` |
| `STUDY_PACK_DIR` | Parent folder for everything generated for the course | `<COURSE_ROOT>/Study Pack/` |
| `COURSE_FILES_DIR` | Folder holding `{COURSE_CODE}_Pre_Assessment.xlsx` and `{COURSE_CODE}_Post_Assessment.xlsx` from Prompt 2 | `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/` |
| `APP_DIR` | Generated, deployable app folder | `<STUDY_PACK_DIR>/<COURSE_CODE>_quiz_app/` |
| `QUIZ_CATALOG` | Unity Catalog catalog for the quiz tables (the user's own catalog) | `labuser..._` |
| `QUIZ_SCHEMA` | Schema for the quiz tables, shared by all courses | `quiz_app` |
| `WAREHOUSE_ID` | SQL warehouse the app and the dashboard use | ID of `shared_warehouse` |
| `HOST_EMAILS` | Comma-separated instructor emails allowed to host and to see the dashboard. Required, never blank (the app refuses host access when it is empty) | `<instructor emails>` |
| `APP_NAME` | Databricks App name | `<course_code lowercase>-quiz` |
| `QUESTIONS_PER_BANK` | Default question count offered to the host | `20` |
| `DEFAULT_TIMER` / `TIMER_OPTIONS` | Seconds per question, and the choices offered to the host | `45` / `30,45,60` |
| `LOCAL_TMP` | Local scratch folder | `/tmp/course_out/` |

---

## 1. DELIVERABLES

| # | Output | Resource |
|---|---|---|
| 1 | Schema and tables (created once, shared by all courses) | `<QUIZ_CATALOG>.<QUIZ_SCHEMA>`: `quiz_questions`, `quiz_sessions`, `quiz_attempts`, `quiz_responses` and five views |
| 2 | Pre and Post questions loaded | `quiz_questions` rows for `COURSE_CODE`, `assessment` = `pre` and `post` |
| 3 | Live quiz app | Folder `APP_DIR`, deployed as Databricks App `APP_NAME` |
| 4 | Host-only dashboard | AI/BI dashboard `{COURSE_CODE} Quiz Results` in `STUDY_PACK_DIR`, published, two pages: **Leaderboard** and **Live quiz pulse** |

---

## 2. RULES

1. **Course agnostic.** Never put a course value inside `generic-quiz-app/`. Every course value comes from the run parameters or the workbooks. Several courses can share one catalog, schema and set of tables because every row carries its `course_code`.
2. **Frozen template.** `generic-quiz-app/` is read only. If it seems to need a change, stop and report it; do not patch it or the generated copy. Record the template version from its `README.md` in the final report.
3. **Never drop or recreate** the shared tables here. Prompt 4 is the only place that removes anything.
4. **Honesty.** Never claim a check or a deployment that did not happen. Separate checks you ran from checks that need a person.
5. **Prefix.** Everything created for a course starts with `{COURSE_CODE}` (the folder `{COURSE_CODE}_quiz_app/`, the dashboard `{COURSE_CODE} Quiz Results`), except the four files inside the app folder, whose names the app and the bundle require, and the app name.
6. **Permissions.** Deployment and dashboard creation need the user's own rights. If creating the app fails with `Invalid delegation claim present in Ctx`, the agent session is not allowed to create apps: stop that step, keep `APP_DIR` ready, report it, and give the user the exact commands to run from their own terminal or notebook (Section 6, step 3).

---

## 3. STEP 1: PREFLIGHT

1. Both workbooks exist in `COURSE_FILES_DIR`. Validate each with `read_bank` from `APP_TEMPLATE/load_questions.py` (it checks the sheet, headers, four distinct options, Option 5 blank, correct answer 1 to 4 and unique questions). Stop and report the problem if either file fails.
2. All template files exist: `app.py`, `requirements.txt`, `app.yaml.template`, `databricks.yml.template`, `quiz_tables.sql`, `load_questions.py`, `quiz_dashboard.template.json`. Note their MD5s to prove they are unchanged at the end.
3. `HOST_EMAILS` is not blank. The user can create tables in `QUIZ_CATALOG` and can use `WAREHOUSE_ID`.

## 4. STEP 2: SCHEMA, TABLES AND VIEWS

Run each statement in `APP_TEMPLATE/quiz_tables.sql` with `{{QUIZ_CATALOG}}` and `{{QUIZ_SCHEMA}}` replaced (`CREATE ... IF NOT EXISTS` for the schema and tables, `CREATE OR REPLACE VIEW` for the views; safe to re-run). If the tables exist from an older template version, add only the missing columns listed in the file's comment (`participant_name` on `quiz_responses`; the `current_*` columns on `quiz_sessions`).

| Table | One row per | Key columns |
|---|---|---|
| `quiz_questions` | question | `course_code`, `assessment` (`pre`/`post`), `question_no`, `difficulty`, `question_text`, `option_1`..`option_4`, `correct_option`, `explanation`, `doc_url` |
| `quiz_sessions` | live session | `session_id`, `course_code`, `assessment`, `host_email`, `num_questions`, `timer_seconds`, `started_at`, `ended_at`, `current_*` (question on screen) |
| `quiz_attempts` | participant per session | `attempt_id`, `session_id`, `participant_name`, `answered_count`, `correct_count`, `score` |
| `quiz_responses` | answer | `attempt_id`, `participant_name`, `question_no`, `selected_option`, `correct_option`, `is_correct`, `points`, `response_ms` |

Views read by the dashboard: `v_quiz_attempts`, `v_quiz_participants`, `v_quiz_responses`, `v_quiz_live`, `v_quiz_live_question`.

## 5. STEP 3: LOAD THE QUESTIONS

`sys.path.append("<APP_TEMPLATE>")`, `from load_questions import load_bank`, then `load_bank(spark, <workbook>, "<QUIZ_CATALOG>.<QUIZ_SCHEMA>.quiz_questions", COURSE_CODE, "pre")` and again with `"post"`. Copy each workbook to `LOCAL_TMP` first if the loader cannot read the workspace path.

Checks:
* Each call returns the workbook's question count (20).
* The table holds exactly that many rows per assessment for `COURSE_CODE`, with the difficulty counts shown in the workbooks' Answer Key.
* Question texts, options and correct options equal the workbook rows.
* Rows of other courses are unchanged (compare their count before and after).

## 6. STEP 4: GENERATE `APP_DIR`

Create only `<STUDY_PACK_DIR>/<COURSE_CODE>_quiz_app/` (create parent folders if needed) with exactly four files:
1. `app.py` and `requirements.txt`: byte-for-byte copies of the template files (confirm MD5).
2. `app.yaml` and `databricks.yml`: from `app.yaml.template` and `databricks.yml.template`, replacing every token: `{{COURSE_TITLE}}`, `{{COURSE_CODE}}`, `{{QUIZ_CATALOG}}`, `{{QUIZ_SCHEMA}}`, `{{HOST_EMAILS}}`, `{{TIMER_OPTIONS}}`, `{{DEFAULT_TIMER}}`, `{{QUESTIONS_PER_BANK}}`, `{{APP_NAME}}`, `{{WAREHOUSE_ID}}`. Quote values containing `:` or `#`.

Nothing else goes in the folder. Checks: exactly those four files; no `{{` left; MD5s of `app.py` and `requirements.txt` equal the template's; the template folder is unchanged.

### Test before deploying (Flask test client)
Import `APP_DIR/app.py` with the `app.yaml` environment set (plus `DATABRICKS_WAREHOUSE_ID` and `HOST_EMAILS`) and use `app.test_client()` with the header `X-Forwarded-Email`:
* `/host` returns 200 for a host email, with timer options 30, 45, 60 and `<option selected>45</option>`.
* `/host`, `/api/host/bank` and `/api/host/start` return 403 for a non-host email and for no email.
* `/api/host/bank?kind=pre` and `?kind=post` each return the loaded question count with the expected difficulty mix. `/api/health` shows `warehouse_set: true`.
* Run a simulated session (start, 2 joins, next, answers, reveal, end). After the background writes finish, confirm 1 session, 2 attempts and the expected number of responses for that `session_id`. Keep these rows until the dashboard check (Step 6), then delete them from all three tables by `session_id` and confirm none remain.

## 7. STEP 5: DEPLOY

1. From `APP_DIR`: `databricks bundle validate`, `databricks bundle deploy`, `databricks bundle run quiz_app` (run CLI commands with `APP_DIR` as the working directory).
2. The bundle gives the app's service principal `CAN_USE` on the warehouse, `SELECT` on `quiz_questions` and `MODIFY` on the other three tables. Because the app also updates `quiz_sessions.ended_at`, additionally run, using the service principal's application ID from `databricks apps get APP_NAME`: `GRANT USE CATALOG ON CATALOG <QUIZ_CATALOG>`, `GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA <QUIZ_CATALOG>.<QUIZ_SCHEMA>`.
3. If the agent session cannot create the app (error above) or the bundle is not available, stop here and give the user these commands to run themselves from `APP_DIR`: `databricks bundle validate`, `databricks bundle deploy`, `databricks bundle run quiz_app`, then the two grants. Mark the deployment and every check below as **not done**. Alternatively create `APP_NAME` with the same resources (`sql-warehouse`, `questions-table`, `sessions-table`, `attempts-table`, `responses-table`) and deploy from `APP_DIR`.
4. After deploy: the app is `RUNNING`, `/api/health` shows `warehouse_set: true`, and the host page shows the loaded question count for each assessment. Report the host URL (`<app url>/host`) and participant URL (`<app url>/`).

### Who can see what
| Surface | Hosts (`HOST_EMAILS`) | Participants |
|---|---|---|
| App page `/` (take the quiz) | yes | yes |
| App page `/host` and every `/api/host/*` call | yes | no, the app answers 403 |
| Dashboard | yes (view access) | no access |

The app itself needs `CAN_USE` for everyone who joins; the host/participant split inside it is enforced by `HOST_EMAILS`, which fails closed when empty. Participants never get a results page.

### Known limitations (tell the instructor)
* Learners are matched by the name they type; sign-in email is not stored.
* Unanswered questions get no response row; the answer is not revealed early when everyone has answered (the host clicks Reveal).
* Live state is in memory on one app instance: a restart ends the current session; rows already written stay.
* The first query after the SQL warehouse has stopped can take a minute while it starts.
* Timestamps are stored in UTC.
* "Top 5 overall" adds a person's Pre and Post points by the name typed when joining (case and extra spaces ignored), so participants must type the same name in both sessions.

## 8. STEP 6: HOST DASHBOARD

**Goal.** One published AI/BI dashboard per course, built from `quiz_dashboard.template.json`, for hosts only. It is deliberately simple.

| Page | Shows |
|---|---|
| Leaderboard | Top 10 Pre, top 10 Post, top 5 overall (Pre + Post points) |
| Live quiz pulse | Only the question on screen now in the latest session; a table with the four option texts as four columns (first row, with how many picked each) and under each the names of the participants who picked it; the correct answer text below, hidden until the "Correct answer: Show or Hide" filter is set to Show |

There is no Overview page, no Pre-vs-Post comparison and no personal results page.

**Steps**
1. Read the template and replace `{{COURSE_CODE}}`, `{{QUIZ_CATALOG}}`, `{{QUIZ_SCHEMA}}` (and `{{COURSE_TITLE}}` if present, JSON-escaped). Confirm no `{{` remains and the result parses as JSON. Never edit the template and never save the rendered copy inside `generic-quiz-app/`.
2. Create it with `POST /api/2.0/lakeview/dashboards`: `display_name` = `{COURSE_CODE} Quiz Results`, `parent_path` = `STUDY_PACK_DIR` (without the `/Workspace` prefix), `warehouse_id` = `WAREHOUSE_ID`, `serialized_dashboard` = the rendered JSON as a string. If one with that name already exists in the folder, update it with `PATCH` instead.
3. Check it while the simulated test session is still in the tables: run every dataset query on the warehouse (statement execution API) and confirm each succeeds; confirm Leaderboard has rows for the session's assessment and Live quiz pulse returns the question, the four options, the names under the options picked, a hidden answer by default and the right option when shown. If only one assessment was simulated, say which leaderboard could not be checked with data. If you cannot take screenshots, say so. Then delete the test rows (Step 4 test).
4. Publish with `POST /api/2.0/lakeview/dashboards/{id}/published`, body `{"embed_credentials": true, "warehouse_id": WAREHOUSE_ID}`. Give view access (`CAN_READ`) only to the emails in `HOST_EMAILS` through `PATCH /api/2.0/permissions/dashboards/{id}`; never add participants, `users` or any other group. Then `GET` the permissions and confirm only the owner and the hosts appear (the workspace `admins` group is inherited and cannot be removed; mention it).
5. Report the dashboard URL and that a person should look at both pages once with real data.

**Limits (tell the instructor).** The dashboard does not update by itself; press Refresh. Attempt rows (leaderboards) appear when the host ends the session; the Live quiz pulse updates answer by answer. Show/Hide is a dashboard filter on the host's own screen.

---

## 9. EXECUTION ORDER

1. Confirm scope and fill in the run parameters.
2. Preflight (Section 3), then schema and tables (4), then load questions (5).
3. Generate `APP_DIR` and test it (6).
4. Deploy (7). If blocked, hand the commands to the user and continue with the dashboard.
5. Create, check, publish and share the dashboard (8), then delete the test rows.

## 10. FINAL REPORT

Report: `COURSE_CODE`; template version; row counts per assessment in `quiz_questions`; `APP_DIR`; the app URLs or the reason the deployment was not done and the commands handed over; the checks run with results and the checks that need a person (a live session with learners, both dashboard pages with real data); the dashboard URL, its pages checked with data and not checked, and who can see it; the known limitations.
