# PROMPT 4: Cleanup of the Quiz App, Dashboard and Schema (course agnostic)

Removes what was created for a course: the quiz rows and optionally the shared schema from Prompt 3, plus the app and dashboard if you deployed or created them later. Prompt 3 itself neither deploys an app nor creates a dashboard, so "not found" is a normal answer for those two. Nothing happens until the user has seen the inventory and confirmed it.

> Study pack prompts: **1** infographic and summary | **2** Pre and Post question workbooks | **3** quiz schema, questions and app folder | **4** cleanup (this file).

---

## 0. RUN PARAMETERS

If `<COURSE_CODE>_quiz_parameters.json` (written by Prompt 3, in `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/`) exists, read it first: `APP_NAME`, `QUIZ_CATALOG`, `QUIZ_SCHEMA`, `WAREHOUSE_ID`, `STUDY_PACK_DIR`, `APP_DIR`, `DASHBOARD_NAME` and the recorded `dashboard_id` and `app_url` fill the table below, and you ask only about what is missing. That file is an input of the course and is never deleted by this prompt.

| Parameter | Description | Default |
|---|---|---|
| `COURSE_CODE` | The course whose objects are removed | required |
| `APP_NAME` | Databricks App to delete | `<course_code lowercase, _ as ->-quiz`, e.g. `genai-dmad-quiz` |
| `STUDY_PACK_DIR` | Folder holding `{COURSE_CODE}_quiz_app/` and the dashboard | `<COURSE_ROOT>/Study Pack/` |
| `QUIZ_CATALOG`, `QUIZ_SCHEMA` | Where the quiz tables live | required |
| `WAREHOUSE_ID` | SQL warehouse used for the statements | required |
| `REMOVE_APP` | Delete the app and its bundle files | `yes` |
| `REMOVE_DASHBOARD` | Unpublish and trash the dashboard `{COURSE_CODE} Quiz Results` | `yes` |
| `REMOVE_RESULTS` | Delete this course's rows in `quiz_sessions`, `quiz_attempts`, `quiz_responses` | `no` |
| `REMOVE_QUESTIONS` | Delete this course's rows in `quiz_questions` | `no` |
| `REMOVE_APP_FOLDER` | Trash `{COURSE_CODE}_quiz_app/` in the workspace | `no` |
| `DROP_SCHEMA` | Drop the five views, four tables and the schema | `no` |

Results are the participants' data: keep them unless the user says otherwise.

---

## 1. RULES

1. **Inventory first, confirm second, delete third.** Run Step 1 and show the result. Ask the user to confirm the exact list. Delete nothing before an explicit yes.
2. **Course scope.** Row deletes always filter on `course_code = '<COURSE_CODE>'` (validated as 2 to 24 uppercase letters, digits or underscores). To clean up a whole track, list the matching course codes in the inventory and confirm each one; never use a wildcard delete. Never delete rows of another course.
3. **The schema is shared.** `DROP_SCHEMA` is allowed only when, after this course's rows are removed, no table in the schema holds a row, and the user confirms by naming the schema. Otherwise skip it and list the other courses found.
4. **Never touch** `generic-quiz-app/`, the prompt files, the course notebooks, `{COURSE_CODE}_course_files/` (the workbooks, parameters file, infographic and summary) or anything outside the objects listed in the inventory.
5. **Honesty.** Report what was deleted, what failed and what was skipped. Confirm each deletion by looking again afterwards. If a call fails with `Invalid delegation claim present in Ctx`, the agent session may not do it: give the user the exact command to run themselves and mark the item **not done**.

---

## 2. STEP 1: INVENTORY (read only)

List, with counts and ids:
* **App:** `databricks apps get <APP_NAME>`: state, URL, service principal. "Not found" is a valid answer.
* **Bundle files:** `~/.bundle/<APP_NAME>/` in the workspace, if present.
* **Dashboard:** `{COURSE_CODE} Quiz Results` in `STUDY_PACK_DIR`: id, lifecycle state, whether it is published.
* **App folder:** `{COURSE_CODE}_quiz_app/` and its files.
* **Rows per table for this course:** `quiz_sessions`, `quiz_attempts`, `quiz_responses` (results) and `quiz_questions` (pre and post).
* **Other courses** in the same tables: row counts per `course_code`, so the user sees what a schema drop would affect.
* **Schema objects:** the four tables and five views.

## 3. STEP 2: CONFIRM

Show the inventory and the planned actions from the flags in Section 0. State plainly what cannot be undone (deleted rows, dropped tables, and a trashed folder after trash is emptied). Wait for an explicit yes, or for the user to change the flags.

## 4. STEP 3: DELETE (in this order, only what was confirmed)

1. **App** (`REMOVE_APP`): `databricks apps delete <APP_NAME>` (stop it first if it is running). If `APP_DIR` has a `databricks.yml` and the app was deployed from the bundle, `databricks bundle destroy` from `APP_DIR` is the cleaner route. Then remove `~/.bundle/<APP_NAME>/` with a workspace delete using `move_to_trash`.
2. **Dashboard** (`REMOVE_DASHBOARD`): unpublish (`DELETE /api/2.0/lakeview/dashboards/{id}/published`), then trash (`DELETE /api/2.0/lakeview/dashboards/{id}`).
3. **Results** (`REMOVE_RESULTS`): `DELETE FROM <catalog>.<schema>.quiz_responses WHERE course_code = '<COURSE_CODE>'`, then `quiz_attempts`, then `quiz_sessions`.
4. **Questions** (`REMOVE_QUESTIONS`): `DELETE FROM <catalog>.<schema>.quiz_questions WHERE course_code = '<COURSE_CODE>'`.
5. **App folder** (`REMOVE_APP_FOLDER`): workspace delete of `{COURSE_CODE}_quiz_app/` with `move_to_trash`.
6. **Schema** (`DROP_SCHEMA`, only under Rule 3): `DROP VIEW` for `v_quiz_live_question`, `v_quiz_live`, `v_quiz_responses`, `v_quiz_participants`, `v_quiz_attempts`; `DROP TABLE` for `quiz_responses`, `quiz_attempts`, `quiz_sessions`, `quiz_questions`; then `DROP SCHEMA` (without `CASCADE`, so it fails safely if anything else is in it).

## 5. STEP 4: VERIFY

* `databricks apps get <APP_NAME>` reports not found (or the app is deleted).
* The dashboard no longer lists in `STUDY_PACK_DIR` and its id returns not found or trashed.
* For each table touched: `SELECT count(*) ... WHERE course_code = '<COURSE_CODE>'` is 0, and the row counts of other courses are unchanged from the inventory.
* If the schema was dropped: `SHOW SCHEMAS IN <catalog>` no longer lists it.
* The files named in Rule 4 still exist.

## 6. FINAL REPORT

Report: what was found; what the user confirmed; what was deleted (with counts), what was skipped and why; verification results; anything that failed and the exact command the user must run themselves; and a reminder that the Pre and Post workbooks, infographic and summary are untouched, so Prompt 3 can recreate the app and dashboard.
