# MASTER PROMPT v3.2: Course Study Pack (simplified)

> **Version note:** v3.0 replaces v2.4 (`Master_Prompt.md`, kept in Git history). It cuts the pack down to five outputs: an icon-first infographic, a summary HTML page with the infographic at the top, Pre- and Post-Assessment workbooks in the Wayground template, and the live quiz app that runs them.
>
> **v3.1:** the Pre and Post questions are also stored in Unity Catalog (`<QUIZ_CATALOG>.quiz_app.quiz_questions`, column `assessment` = `pre` or `post`), and participant results go to `quiz_attempts` (plus `quiz_sessions` and `quiz_responses`). The app reads and writes only these tables through a SQL warehouse; Lakebase and workbook folders are no longer used. `generic-quiz-app/` is frozen; each course gets its own generated folder `<COURSE_CODE>_quiz_app/`, which is what gets deployed.
>
> **v3.2:** adds Deliverable 6, an AI/BI results dashboard (Overview, Leaderboard, Live session, My results) created from the frozen `generic-quiz-app/quiz_dashboard.template.json`. `quiz_responses` now also stores `participant_name` so live answers show by name, `quiz_sessions` stores the question on screen (`current_*` columns, updated on Next), and `quiz_tables.sql` also creates five views the dashboard reads.

---

## 0. RUN PARAMETERS

Fill these in, or detect them from the course materials.

| Parameter | Description | Default / example |
|---|---|---|
| `COURSE_TITLE` | Full course title, read from the agenda or first notebook | `<Course Title>` |
| `COURSE_CODE` | Uppercase filename prefix, 3 to 6 letters: the initials of the significant words in the title, or the official short code if there is one | `SMMV` |
| `COURSE_ROOT` | Workspace folder with the course notebooks | `/Workspace/Users/<user>/<course>/` |
| `PREREQ_SOURCE` | Where the prerequisites are listed (agenda notebook or course overview) | `<COURSE_ROOT>/00 AGENDA` |
| `DOCS_BASE_URL` | Official documentation site used for links and Pre-Assessment sources | `https://docs.databricks.com/aws/en/` |
| `REPO_ROOT` | This Git folder | `/Workspace/Users/<user>/dbrx_study_pack` |
| `STUDY_PACK_DIR` | Parent folder for everything generated for the course | `<COURSE_ROOT>/Study Pack/` |
| `COURSE_FILES_DIR` | Folder holding the course material files: infographic, summary page, Pre and Post workbooks | `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/` |
| `WAYGROUND_TEMPLATE` | The Wayground import template | `<REPO_ROOT>/generic-quiz-app/Wayground Assessment Template.xlsx` |
| `APP_TEMPLATE` | The frozen quiz app template (read only, never edited) | `<REPO_ROOT>/generic-quiz-app/` |
| `APP_DIR` | Generated, deployable app folder for this course | `<STUDY_PACK_DIR>/<COURSE_CODE>_quiz_app/` |
| `QUIZ_CATALOG` | Unity Catalog catalog for the quiz tables (the lab user's own catalog) | `labuser17283741_1797621344` |
| `QUIZ_SCHEMA` | Schema for the quiz tables, shared by all courses | `quiz_app` |
| `WAREHOUSE_ID` | SQL warehouse the app uses | ID of `shared_warehouse` |
| `QUESTIONS_PER_BANK` | Questions written per assessment | `20` |
| `DEFAULT_TIMER` | Default seconds per question | `45` |
| `TIMER_OPTIONS` | Timer choices offered to the host | `30, 45, 60` |
| `HOST_EMAILS` | Comma-separated instructor emails allowed to host and to view the dashboard. Required: never blank (the app refuses host access when it is empty) | `<instructor emails>` |
| `APP_NAME` | Databricks App name | `<course_code lowercase>-quiz` |
| `LOCAL_TMP` | Local scratch folder for building files | `/tmp/course_out/` |

---

## 1. DELIVERABLES

Unless the user asks for a subset, produce exactly these outputs. Every filename starts with `{COURSE_CODE}_`.

| # | Output | File or resource |
|---|---|---|
| 1 | Icon-first course infographic | `{COURSE_CODE}_Course_Infographic.png` (and `.svg` if rendered as vector) |
| 2 | Course summary HTML page with the infographic at the top | `{COURSE_CODE}_Course_Summary.html` |
| 3 | Pre-Assessment, 20 questions, Wayground template, also loaded into Unity Catalog | `{COURSE_CODE}_Pre_Assessment.xlsx` and `quiz_questions` rows with `assessment = 'pre'` |
| 4 | Post-Assessment, 20 questions, Wayground template, also loaded into Unity Catalog | `{COURSE_CODE}_Post_Assessment.xlsx` and `quiz_questions` rows with `assessment = 'post'` |
| 5 | Live quiz app that runs both assessments | Folder `APP_DIR` (`{COURSE_CODE}_quiz_app/`), deployed as Databricks App `APP_NAME` |
| 6 | Host-only results dashboard (Pre vs Post overview, top 10 and top 5, accuracy vs time, live question with who picked which option) | AI/BI dashboard `{COURSE_CODE} Quiz Results` in `STUDY_PACK_DIR`, published, shared with `HOST_EMAILS` only |

Working file (not a deliverable): `course_data.json`, the single source of truth for everything above.

If a subset is requested, build only those outputs, and name the skipped ones in the final report.

---

## 2. GLOBAL RULES

1. **Source fidelity.** Use only the course materials, plus official documentation pages for the Pre-Assessment (Section 5). Do not invent modules, concepts, commands, features, URLs or answers. If something is missing, say so in the Notes and Gaps section of the HTML page.
2. **Read everything.** A module is one agenda entry, usually one numbered notebook (lecture, demo or lab). Keep the course's own numbering and order. Read every cell of every module. Skip the agenda notebook and `Includes/` helpers except for metadata (duration, prerequisites).
3. **Lab confidentiality.** Unless the course says otherwise, treat every lab, and any cell labelled Checkpoint, Answer or Solution, as confidential. Describe what is practised, never the solution values or code.
4. **One dataset.** Build `course_data.json` first and generate every output from it. Never retype content by hand. It holds:
   - `course`: title, code, subtitle, objective, audience (or `null`), prerequisites, duration, workflow stages
   - `modules[]`: number, title, type (Lecture, Demo or Lab), duration, objective, 3 to 5 concepts, tools and commands, takeaways, source notebook path
   - `glossary[]`: term, definition, module numbers
   - `docs[]`: topic, title, URL, modules, verification status and date
   - `pre_questions[]` and `post_questions[]`: the question records (Section 5)
5. **Files.** Run `%pip install openpyxl qrcode pillow matplotlib` first. Build each file in `LOCAL_TMP`, then copy it to `COURSE_FILES_DIR` in one whole-file write (writing `.xlsx` straight to a `/Volumes` path fails). After copying, confirm that size and MD5 match.
6. **URLs.** Keep URLs exactly as the course gives them. When internet access is available, check each one with an HTTP GET (follow redirects, 10-second timeout). If a URL cannot be checked, mark it `unverified` and list it in Notes and Gaps; do not use it for a QR code.
7. **Honesty.** Never claim a check, an image generation or a deployment that did not happen. Separate checks you ran from checks that need a person to look.
8. **Course-agnostic and prefixed.** Nothing course-specific lives in `generic-quiz-app/` (which also holds the Wayground workbook template); every course value comes from the run parameters and `course_data.json`. Create `STUDY_PACK_DIR` and `COURSE_FILES_DIR` if they do not exist. Every file and folder this prompt creates for a course starts with `{COURSE_CODE}` (the four files in Section 1 deliverables 1 to 4, the folder `{COURSE_CODE}_course_files/` that holds them, the folder `{COURSE_CODE}_quiz_app/`, the dashboard `{COURSE_CODE} Quiz Results`, the app `APP_NAME`). The only exceptions are the four files inside `{COURSE_CODE}_quiz_app/` (`app.py`, `requirements.txt`, `app.yaml`, `databricks.yml`), which keep their fixed names because the app and the bundle require them. Several courses can share one catalog, schema and set of tables because every row carries its `course_code`.

---

## 3. DELIVERABLE 1: ICON-FIRST INFOGRAPHIC

**Goal.** One portrait page (about 8:11, at least 2400 px wide) that summarises the whole course mostly through icons and graphics. The HTML page carries the full text, so the image is a visual digest, not a second copy.

**Layout, top to bottom**
1. **Header:** course title, subtitle, and icon stats (modules, lectures, demos, labs, total duration).
2. **Course journey:** 6 to 8 icon stages joined by arrows, each with a label of no more than 2 words. Base it on the course's own learning journey when one exists.
3. **Module cards:** one per module, in course order. Each card has a number badge, a short title (no more than 4 words), a type-and-duration badge coloured by module type, one large module icon, and exactly 3 concept chips (an icon plus no more than 3 words each).
4. **Key terms:** 8 to 12 terms, each with an icon and a definition of no more than 6 words.
5. **Learn more:** 4 to 8 QR codes made only from verified documentation URLs, each with a topic label of no more than 2 words.
6. **Legend:** module-type colours (Lecture, Demo, Lab).

**Text budget:** about 350 visible words or fewer on the whole image. No sentences, objectives or takeaways on module cards.

**Icon rules**
- Use one flat, consistent icon style, with icons in the module-type colour.
- Use generic symbols only (layers, code brackets, database, magnifier, sigma, table grid, puzzle piece, clock, chart, gauge, rocket, people, key, shield, bell, flask, flag). No vendor logos, mascots, screenshots or emoji glyphs.
- Each icon must match its concept. Labs show what is practised ("Define", "Query", "Visualize"), never answers.

**Rendering**
- If an image-generation tool is available, write a self-contained prompt from `course_data.json` that follows the layout above, and save it in the HTML page's appendix.
- Otherwise, say so, and render the image with Python: `matplotlib` for layout, icons drawn as vector shapes with `matplotlib.patches`, and `qrcode` with `pillow` for QR codes. Save it as PNG, and also as SVG when practical.

**Checks (run them and report the results)**
- Every module has a card, in the right order, with the right number and type.
- The word limits above hold (assert them in code), and the total word count is reported.
- Text fits inside its panel with no overlap (measure it with `matplotlib.textpath.TextPath`), and nothing is cut off at the bottom.
- Each QR code decodes to its exact URL (with `pyzbar` or `opencv` if installable; otherwise report that it was not decoded).
- If you cannot view the image yourself, ask the user to check it.

---

## 4. DELIVERABLE 2: COURSE SUMMARY HTML PAGE

**Goal.** One standalone, responsive, printable page that holds the full course summary, with the infographic at the top.

**Sections, in order**
1. **Header:** course title and subtitle.
2. **Course infographic:** the image from Deliverable 1, embedded once (PNG as a base64 data URI, or inline SVG) so the page works on its own, with an "Open full-size image" link to the file next to the page. Re-embed it whenever the image is regenerated.
3. **Course overview:** objective, audience (or "Not stated in course materials"), prerequisites, learning outcomes, and a module table (number, title, type, duration).
4. **Module summaries:** for each module: objective; key concepts; tools and commands; for demos, the purpose, main steps and outcome; for labs, the skills practised only (Rule 3); and 3 to 5 takeaways. Write "Not applicable" for a subsection that does not fit the module type.
5. **Glossary:** alphabetical table of term, definition and module(s), about 2 to 3 terms per module.
6. **Documentation links:** grouped by topic, with title, link, related modules and verification status.
7. **Notes and gaps:** missing information, modules summarised only partly, unverified URLs, and capabilities that were unavailable (for example, no image-generation tool).

**Design**
- Clickable table of contents (sticky on desktop), modules colour-coded by type, consistent headings, styled tables.
- Inline CSS only; no external scripts, fonts or trackers.
- External links open in a new tab with `rel="noopener noreferrer"`.
- Print CSS hides the navigation and keeps the colours.
- Image alt text, readable contrast, and HTML-escaped text.

**Checks:** every TOC anchor resolves; every module appears; the glossary is sorted; the embedded image decodes to the same bytes as the image file; no lab solution or checkpoint content appears.

---

## 5. DELIVERABLES 3 AND 4: PRE- AND POST-ASSESSMENTS (WAYGROUND TEMPLATE)

### 5.1 Content

| | Pre-Assessment | Post-Assessment |
|---|---|---|
| Questions | 20 (`QUESTIONS_PER_BANK`) | 20 (`QUESTIONS_PER_BANK`) |
| Tests | The course **prerequisites** | The course **content** |
| Source | Official docs on `DOCS_BASE_URL`, one verified page per question | The course modules |
| Difficulty (Easy / Medium / Hard) | 12 / 6 / 2 | 6 / 10 / 4 |
| Coverage | Every prerequisite gets at least 2 questions (merge into at most 10 prerequisite areas if needed) | Every lecture module and the capstone lab; list any module with no question and why |

**Pre-Assessment steps:** read the prerequisites from `PREREQ_SOURCE` (if none are listed, use what the first lecture assumes, and note it); find a basic official page for each; verify it; then write questions from that page's text only. Test fundamentals, not features the course itself teaches.

**Question rules (both assessments)**
- Exactly four choices and exactly one correct answer.
- Each choice starts with a relevant emoji that does not hint at the answer (never ✅ or ❌).
- Questions are answerable within the default timer: no more than 30 words per question and 15 per choice.
- Correct answers spread 5/5/5/5 across options 1 to 4, never the same option more than twice in a row.
- Choices are similar in length; distractors are plausible; no trick questions.
- No question, or near-duplicate idea, appears in both assessments.
- No lab solutions.
- Each record holds: number, module (`<number> - <title>`, or `Prereq - <area>` for the Pre-Assessment), topic, difficulty, question, four choices, correct option (1 to 4), a one-sentence explanation (no more than 30 words, citing the module or paraphrasing the doc page), and, for the Pre-Assessment, `doc_url`.

### 5.2 Workbook layout

Load `WAYGROUND_TEMPLATE` with openpyxl and write into a **copy** of it, so its formatting and validation are kept.

**Sheet 1: `Create a Quiz`** (the sheet Wayground and the app import)
- Row 1: the template's 11 headers, unchanged: `Question Text`, `Question Type`, `Option 1` to `Option 5`, `Correct Answer`, `Time in seconds`, `Image Link`, `Answer explanation`.
- Row 2: the template's guidance row, copied word for word.
- Rows 3 to 22: one question per row, in order.

| Column | Value |
|---|---|
| `Question Text` | The question |
| `Question Type` | `Multiple Choice` |
| `Option 1` to `Option 4` | The four choices, emoji included, no `A.` prefix |
| `Option 5` | Blank |
| `Correct Answer` | Number 1 to 4 |
| `Time in seconds` | `DEFAULT_TIMER` (45) |
| `Image Link` | Blank |
| `Answer explanation` | The explanation |

**Sheet 2: `Answer Key`** (instructor reference; the table loader reads difficulty, module, topic and documentation reference from it)
- Columns: `Question No.`, `Question Text`, `Difficulty`, `Correct Answer`, `Correct Answer Text`, `Module`, `Topic`, `Explanation`, and, for the Pre-Assessment, `Documentation Reference`.
- `Question Text` must equal the Sheet 1 text exactly, and `Difficulty` must be `Easy`, `Medium` or `Hard`. The loader matches on these headers; any other difficulty label becomes `Medium`.
- Derive `Correct Answer Text` from the option the number points to; never type it separately.

**Formatting:** bold, wrapped headers; guidance row in small italics; freeze panes at `A3` on Sheet 1 and `A2` on Sheet 2; wide columns for question, options and explanation.

**Classification:** both workbooks contain the answers, so they are instructor-facing. Never give them to learners.

### 5.3 Checks (read the saved files back from disk)
- Sheet names and order are `Create a Quiz`, then `Answer Key`; row 1 and row 2 match the template exactly.
- Exactly 20 question rows in each file; four non-empty, distinct options; `Option 5` blank; `Correct Answer` an integer 1 to 4; `Time in seconds` equal to `DEFAULT_TIMER`; explanation present.
- The Answer Key has one row per question, matching text, and a correct-answer text equal to the pointed-to option.
- Difficulty counts and the 5/5/5/5 answer spread match Section 5.1.
- No question text is shared between the two files.
- Pre-Assessment: every prerequisite has at least 2 questions, and every `Documentation Reference` was verified.
- Report that an actual Wayground import has not been tested, unless it was.

### 5.4 Load both assessments into Unity Catalog

The workbooks are the Wayground copy; the table is what the app uses. Load the table from the saved, checked workbooks, never from separately typed data.

1. Create the schema and tables if they do not exist: run each statement in `APP_TEMPLATE/quiz_tables.sql` with `{{QUIZ_CATALOG}}` and `{{QUIZ_SCHEMA}}` replaced. The tables are shared by every course; never drop or recreate them. If the tables already exist from an earlier version, add only the missing columns listed in the file's comment (`participant_name` on `quiz_responses`; the `current_*` columns on `quiz_sessions`). The same file also creates the five views `v_quiz_attempts`, `v_quiz_participants`, `v_quiz_responses`, `v_quiz_live` and `v_quiz_live_question` that the dashboard reads (`CREATE OR REPLACE VIEW`, safe to re-run).

| Table | One row per | Key columns |
|---|---|---|
| `quiz_questions` | question | `course_code`, `assessment` (`pre`/`post`), `question_no`, `difficulty`, `question_text`, `option_1`..`option_4`, `correct_option`, `explanation`, `doc_url` |
| `quiz_sessions` | live session | `session_id`, `course_code`, `assessment`, `host_email`, `num_questions`, `timer_seconds`, `started_at`, `ended_at` |
| `quiz_attempts` | participant per session (results) | `attempt_id`, `session_id`, `participant_name`, `answered_count`, `correct_count`, `score` |
| `quiz_responses` | answer | `attempt_id`, `question_no`, `selected_option`, `correct_option`, `is_correct`, `points`, `response_ms` |

2. Load each workbook with the template loader (it validates the rows and replaces only this course's rows for that assessment, so re-running never duplicates):
   `sys.path.append("<APP_TEMPLATE>")`, then `from load_questions import load_bank` and `load_bank(spark, <workbook>, "<QUIZ_CATALOG>.<QUIZ_SCHEMA>.quiz_questions", COURSE_CODE, "pre")`, and the same with `"post"`.
3. Checks: each call returns 20; the table holds exactly 20 rows per assessment for `COURSE_CODE`, with difficulty counts 12/6/2 (pre) and 6/10/4 (post); question texts and correct options equal the workbook rows; rows of other courses are unchanged (compare their count before and after).

---

## 6. DELIVERABLE 5: LIVE QUIZ APP

**Goal.** A Databricks App, generated from the frozen `APP_TEMPLATE` into `APP_DIR` and deployed from there, in which the instructor hosts the Pre- or Post-Assessment live and learners join from a link. Questions come from `quiz_questions`; results go to `quiz_sessions`, `quiz_attempts` and `quiz_responses`.

### 6.1 Required behaviour

**Host page (`/host`), before the session opens.** The host chooses:
- **Assessment:** Pre-Assessment or Post-Assessment
- **Number of questions:** a dropdown from 1 to the number of rows in `quiz_questions` for this course and assessment, defaulting to `QUESTIONS_PER_BANK` (20) or the pool size if smaller. The host page shows the pool size and its difficulty mix, with a **Reload questions** button that re-reads the table. The app picks that many questions at random while keeping the difficulty mix, ordered Easy to Hard.
- **Timer:** `TIMER_OPTIONS` (30, 45, 60 seconds), defaulting to `DEFAULT_TIMER` (45)

The settings are fixed once the host clicks **Open session**. To change them, end the session and open a new one.

**During the session:** the host starts each question, can reveal the answer early, sees how many have answered and the answer distribution, and sees a leaderboard. Learners on `/` join by name, answer within the timer, then see whether they were right, plus the explanation. Faster correct answers score more points.

**Results:** written to Unity Catalog in the background (three retries): a `quiz_sessions` row when the session opens (its `ended_at` set when it ends), a `quiz_responses` row per answer, and a `quiz_attempts` row per participant when the session ends. If a write fails, the quiz keeps running, the host page shows the error, and the unsaved row is printed in the app log.

### 6.2 Template (frozen, generic template v2)

`generic-quiz-app/` is final and must never be edited, renamed or deployed directly. It contains only:

| File | Use |
|---|---|
| `app.py` | The quiz app; no course values inside (all come from `app.yaml`). Copied unchanged. |
| `requirements.txt` | `flask`, `gunicorn`, `databricks-sdk`. Copied unchanged. |
| `app.yaml.template` | Start command and environment, with `{{...}}` tokens. Becomes `app.yaml`. |
| `databricks.yml.template` | Bundle with the app, its SQL warehouse resource and the four table resources. Becomes `databricks.yml`. |
| `quiz_tables.sql` | Table DDL (Section 5.4). Not copied. |
| `load_questions.py` | Workbook-to-table loader (Section 5.4). Not copied. |
| `README.md` | Template description. Not copied. |
| `quiz_dashboard.template.json` | Dashboard template (Section 6.7). Rendered, not copied. |
| `Wayground Assessment Template.xlsx` | Wayground workbook template (Section 5.2). Copied and filled for each assessment, never edited. |

If the template seems to need a change, stop and report it; do not patch it or the generated copy. Record "generic template v2" in the final report.

### 6.3 Generate the course app folder `APP_DIR`

For each course, create only `<STUDY_PACK_DIR>/<COURSE_CODE>_quiz_app/` with exactly these four files:
1. `app.py` and `requirements.txt`: byte-for-byte copies of the template files (confirm MD5 matches).
2. `app.yaml` from `app.yaml.template`, and `databricks.yml` from `databricks.yml.template`, replacing every token: `{{COURSE_TITLE}}`, `{{COURSE_CODE}}`, `{{QUIZ_CATALOG}}`, `{{QUIZ_SCHEMA}}`, `{{HOST_EMAILS}}`, `{{TIMER_OPTIONS}}` (as `30,45,60`), `{{DEFAULT_TIMER}}`, `{{QUESTIONS_PER_BANK}}`, `{{APP_NAME}}`, `{{WAREHOUSE_ID}}`. Quote values containing `:` or `#` in YAML.

Nothing else goes in the folder: no workbooks, notebooks or scratch files. Re-running a course overwrites the four files in its own folder only.

### 6.4 Deploy
1. From `APP_DIR`: `databricks bundle validate`, then `databricks bundle deploy`, then `databricks bundle run quiz_app` (run CLI commands with `APP_DIR` as the working directory).
2. The bundle gives the app's service principal `CAN_USE` on the warehouse, `SELECT` on `quiz_questions` and `MODIFY` on the other three tables. Because the app also updates `quiz_sessions.ended_at`, additionally grant the service principal (its application ID from `databricks apps get APP_NAME`): `GRANT USE CATALOG ON CATALOG <QUIZ_CATALOG>`, `GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA <QUIZ_CATALOG>.<QUIZ_SCHEMA>`.
3. If bundle deploy is not available, create the app `APP_NAME` with the same resources (resource names `sql-warehouse`, `questions-table`, `sessions-table`, `attempts-table`, `responses-table`) and deploy from `APP_DIR`.

### 6.5 Checks
- `APP_DIR` holds exactly `app.py`, `requirements.txt`, `app.yaml`, `databricks.yml`; no `{{` is left; `app.py` and `requirements.txt` match the template MD5s; the template folder is unchanged.
- Before deploy: import `APP_DIR/app.py` with the `app.yaml` environment set and use the Flask test client: `/host` shows the timer options 30, 45, 60 with 45 selected; `/api/host/bank?kind=pre` and `?kind=post` return 20 questions each with the Section 5.1 mix; run a simulated session (open, 2 joins, answers, reveal, finish) under `course_code` of the course, then confirm 1 session, 2 attempts and the expected number of responses in the tables, and keep those test rows until the dashboard check in 6.7 is done; then delete them by `session_id` (in all four tables) and confirm no rows of that session remain.
- After deploy: the app is RUNNING, `/api/health` shows `warehouse_set: true`, and the host page shows 20 questions for each assessment.
- Report the host URL (`<app url>/host`) and the participant URL (`<app url>/`), plus a results query for the instructor: attempts joined to sessions for `COURSE_CODE`, by assessment.

### 6.6 Known limitations (state them to the instructor)
- Learners are matched by the name they type; sign-in email is not stored.
- Unanswered questions get no response row.
- The answer is not revealed early when everyone has answered; the host clicks Reveal.
- Live state is in memory on one app instance, so a restart ends the current session; rows already written stay.
- The first query after the SQL warehouse has stopped can take a minute while it starts.
- Timestamps are stored in UTC.
- Pre vs Post for a person is matched by the name typed when joining (case and extra spaces are ignored), so participants must type the same name in both sessions.

### 6.6a Who can see what (hosts vs participants)

| Surface | Hosts (`HOST_EMAILS`) | Participants |
|---|---|---|
| App page `/` (take the quiz) | yes | yes |
| App page `/host` and every `/api/host/*` call | yes | no, the app answers 403 |
| Results dashboard | yes (view access) | no access |

The app itself needs `CAN_USE` for everyone who joins; the host/participant split inside it is enforced by `HOST_EMAILS`, which must hold at least one email (the app fails closed when it is empty). The dashboard is shared only with the hosts. Check all three: `/host` returns 403 for a non-host email and 200 for a host email, `/api/host/start` returns 403 for a non-host, and the dashboard permissions list no group or user other than the owner and the hosts.

### 6.7 Dashboard (Deliverable 6)

**Goal.** One published AI/BI dashboard per course, built from the frozen template, that shows Pre vs Post performance and the live question to the hosts only (participants never get dashboard access). Pages:

| Page | Shows |
|---|---|
| Overview | Participants, average Pre and Post accuracy, average improvement, score bands, % correct by difficulty, each participant Pre vs Post |
| Leaderboard | Top 10 Pre, top 10 Post, top 5 overall, accuracy vs average answer time |
| Live session | Only the question on screen now in the latest session; a table with the four option texts as four columns (first row, with how many picked each) and under each the names of the participants who picked it; below, the correct answer text, hidden until the "Correct answer: Show or Hide" filter is set to Show |
| My results | A participant picks their name to see their Pre and Post accuracy, improvement, best score, % correct by difficulty and every answer |

**Steps**
1. Make sure Section 5.4 step 1 ran, so the tables and the four views exist and the app has written the `participant_name` column.
2. Read `APP_TEMPLATE/quiz_dashboard.template.json` and replace `{{COURSE_TITLE}}`, `{{COURSE_CODE}}`, `{{QUIZ_CATALOG}}` and `{{QUIZ_SCHEMA}}` (JSON-escape the course title). Confirm no `{{` remains and the result parses as JSON. Never edit the template, and never save the rendered copy inside `generic-quiz-app/`.
3. Create the dashboard with `POST /api/2.0/lakeview/dashboards`: `display_name` = `{COURSE_CODE} Quiz Results`, `parent_path` = `STUDY_PACK_DIR`, `warehouse_id` = `WAREHOUSE_ID`, `serialized_dashboard` = the rendered JSON as a string. If a dashboard of that name already exists in that folder, update it instead of creating a second one.
4. Check it while the simulated test session from 6.5 is still in the tables (one Pre session with 2 participants is enough): read every widget's query result and confirm no widget is in `ERROR` or `EMPTY_RENDER`, and take a screenshot of each page. On the Live session page confirm the question text, the four options, the names under the options they picked, that the answer is hidden by default and that Show reveals the right option. The Overview and Leaderboard pages need both a Pre and a Post test session; if only one was run, say which pages could not be checked with data. Then delete the test rows (6.5).
5. Publish with `POST /api/2.0/lakeview/dashboards/{id}/published`, body `{"embed_credentials": true, "warehouse_id": WAREHOUSE_ID}`. With embedded credentials, viewers need access to the dashboard but not to the tables. Give view access (`CAN_READ`) only to the emails in `HOST_EMAILS` through `PATCH /api/2.0/permissions/dashboards/{id}`; never add participants, `users` or any other group. Then `GET` the permissions and confirm only the owner and the hosts are listed.
6. Report the dashboard URL and that a person should look at the pages once with real data.

**Limits (state them to the instructor)**
- The dashboard does not update by itself; viewers press Refresh to see new answers. Answers are written within a few seconds.
- Attempt rows (and so the Overview and leaderboards) appear when the host ends the session; the Live session page updates answer by answer.
- Show/Hide is a dashboard filter set on the host's own screen. Participants have no dashboard access, so they never see the answer, the options picked by others or the names under them; the host projects the Live session page only when ready.
- The My results page is a host lookup (pick any participant); participants do not get a results page of their own.
- It shows only rows for this `COURSE_CODE`.

---

## 7. EXECUTION ORDER

1. Confirm the scope and fill in the run parameters (Section 0).
2. Read the course and build `course_data.json` (Section 2).
3. Write and validate the Pre- and Post-Assessment workbooks, then load and check them in `quiz_questions` (Section 5).
4. Render and validate the infographic (Section 3).
5. Build and validate the HTML page with the infographic embedded (Section 4).
6. Generate `APP_DIR` from the frozen template, test, deploy and check it (Section 6).
7. Create, check and publish the results dashboard (Section 6.7), then delete the test session rows.
8. Copy the infographic, summary page and both workbooks to `COURSE_FILES_DIR` and confirm size and checksum. `APP_DIR` and the dashboard stay beside it in `STUDY_PACK_DIR`.

## 8. FINAL REPORT

Report:
- The `COURSE_CODE` chosen, and each output with its path (or the app URLs)
- Outputs skipped, and why
- Checks run, with results, and checks that need a person (viewing the image, a real Wayground import, a live session with learners)
- The Notes and Gaps summary
- The dashboard URL, the pages checked with data, and the pages not checked
- The app template version used (generic template v2), `APP_DIR`, and the row counts per assessment in `quiz_questions` for `COURSE_CODE`
