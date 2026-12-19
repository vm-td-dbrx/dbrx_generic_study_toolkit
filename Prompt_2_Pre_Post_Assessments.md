# PROMPT 2: Pre- and Post-Assessment Question Workbooks (Wayground template, Excel)

Produces two Excel workbooks for one course, in the Wayground import format: a Pre-Assessment that tests the prerequisites and a Post-Assessment that tests the course content. This prompt is independent. It reads the course itself and only writes Excel files. Loading the questions into tables and running a live quiz is Prompt 3.

> Study pack prompts: **1** infographic and summary | **2** Pre and Post question workbooks (this file) | **3** quiz schema, questions and app folder | **4** cleanup.

---

## 0. RUN PARAMETERS

| Parameter | Description | Default / example |
|---|---|---|
| `COURSE_TITLE` | Full course title | `<Course Title>` |
| `COURSE_CODE` | File prefix `<TRACK>_<SHORT>`, the same code as in Prompt 1 (tracks: `GENAI` (generative AI), `DE` (data engineering), `DA` (data analyst), `ML` (machine learning), `SP` (Spark); other tracks can be added with a short uppercase token); at most 24 uppercase letters, digits or underscores | `GENAI_DMAD` |
| `COURSE_ROOT` | Workspace folder with the course notebooks | `/Workspace/Users/<user>/<course>/` |
| `PREREQ_SOURCE` | Where the prerequisites are listed | `<COURSE_ROOT>/AGENDA` |
| `DOCS_BASE_URL` | Official documentation site for the Pre-Assessment sources | `https://docs.databricks.com/aws/en/` |
| `REPO_ROOT` | This Git folder | `/Workspace/Users/<user>/dbrx_generic_study_toolkit` |
| `WAYGROUND_TEMPLATE` | Wayground import template (read only) | `<REPO_ROOT>/Wayground Assessment Template.xlsx` |
| `STUDY_PACK_DIR` | Parent folder for everything generated for the course | `<COURSE_ROOT>/Study Pack/` |
| `COURSE_FILES_DIR` | Where the workbooks are saved | `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/` |
| `QUESTIONS_PER_BANK` | Questions per assessment | `20` |
| `DEFAULT_TIMER` | Seconds per question | `45` |
| `LOCAL_TMP` | Local scratch folder | `/tmp/course_out/` |

---

## 1. DELIVERABLES

| # | Output | File |
|---|---|---|
| 1 | Pre-Assessment, 20 questions | `{COURSE_CODE}_Pre_Assessment.xlsx` |
| 2 | Post-Assessment, 20 questions | `{COURSE_CODE}_Post_Assessment.xlsx` |

Excel only. Nothing is loaded into a table and no app is built here. Working file (not a deliverable): `questions.json` in `LOCAL_TMP`, the single source for both workbooks.

---

## 2. GLOBAL RULES

1. **Source fidelity.** Questions come only from the course modules (Post) and from official documentation pages on `DOCS_BASE_URL` (Pre). Do not invent modules, concepts, commands, features, URLs or answers.
2. **Read everything.** A module is one agenda entry, usually one numbered notebook. Keep the course's numbering. Read every cell of every module; skip the agenda notebook and `Includes/` helpers except for metadata. Notebooks hold much HTML and CSS: export the source and strip the markup before reading.
3. **Lab confidentiality.** Treat every lab, and any cell labelled Checkpoint, Answer or Solution, as confidential. Questions on a lab test the concept the lecture also teaches, never solution values or code.
4. **URLs.** When internet access is available, check every documentation URL with an HTTP GET (follow redirects, 10-second timeout). A page that cannot be checked is `unverified` and must not be used for a question. If a URL redirects to a page with a different subject, do not use it.
5. **Files.** Build each file in `LOCAL_TMP`, then copy it to `COURSE_FILES_DIR` in one whole-file write (writing `.xlsx` straight to a `/Volumes` path fails). Confirm size and MD5 after copying.
6. **Honesty.** Never claim a check that did not happen. State that an actual Wayground import was not tested unless it was.
7. **Prefix.** Every file starts with `{COURSE_CODE}_`.
8. **Classification.** Both workbooks contain the answers, so they are instructor-facing. Never give them to learners.

---

## 3. CONTENT

| | Pre-Assessment | Post-Assessment |
|---|---|---|
| Questions | 20 | 20 |
| Tests | The course **prerequisites** | The course **content** |
| Source | Official docs on `DOCS_BASE_URL`, one verified page per question | The course modules |
| Difficulty (Easy / Medium / Hard) | 12 / 6 / 2 | 6 / 10 / 4 |
| Coverage | Every prerequisite gets at least 2 questions (merge into at most 10 prerequisite areas if needed) | Every lecture module and the capstone lab; list any module with no question and why |

**Pre-Assessment steps:** read the prerequisites from `PREREQ_SOURCE` (if none are listed, use what the first lecture assumes, and note it); find a basic official page for each; verify it; then write questions from that page's text only. Test fundamentals, not features the course itself teaches.

**Question rules (both assessments)**
* Exactly four choices and exactly one correct answer.
* Each choice starts with a relevant emoji that does not hint at the answer (never a tick or a cross). Assign emoji by position, not by correctness.
* No more than 30 words per question and 15 per choice, so each is answerable within the default timer.
* Correct answers spread 5/5/5/5 across options 1 to 4, never the same option more than twice in a row. Fix the position sequence first, then place the correct choice at that position.
* Choices are similar in length; distractors are plausible; no trick questions.
* No question, or near-duplicate idea, appears in both assessments.
* No lab solutions.
* Each record holds: number, module (`<number> - <title>`, or `Prereq - <area>` for the Pre-Assessment), topic, difficulty, question, four choices, correct option (1 to 4), a one-sentence explanation (no more than 30 words, citing the module or paraphrasing the doc page), and for the Pre-Assessment a `doc_url`.

---

## 4. WORKBOOK LAYOUT

Load `WAYGROUND_TEMPLATE` with openpyxl and write into a **copy** of it, so its formatting and validation are kept. Never edit the template.

**Sheet 1: `Create a Quiz`** (the sheet Wayground and Prompt 3 import)
* Row 1: the template's 11 headers, unchanged: `Question Text`, `Question Type`, `Option 1` to `Option 5`, `Correct Answer`, `Time in seconds`, `Image Link`, `Answer explanation`.
* Row 2: the template's guidance row, copied word for word.
* Rows 3 to 22: one question per row, in order.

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

**Sheet 2: `Answer Key`** (instructor reference; Prompt 3 reads difficulty, module, topic and documentation reference from it)
* Columns: `Question No.`, `Question Text`, `Difficulty`, `Correct Answer`, `Correct Answer Text`, `Module`, `Topic`, `Explanation`, and for the Pre-Assessment `Documentation Reference`.
* `Question Text` must equal the Sheet 1 text exactly, and `Difficulty` must be exactly `Easy`, `Medium` or `Hard`. Any other label is loaded as `Medium`.
* Derive `Correct Answer Text` from the option the number points to; never type it separately.

**Formatting:** bold, wrapped headers; guidance row in small italics; freeze panes at `A3` on Sheet 1 and `A2` on Sheet 2; wide columns for question, options and explanation.

---

## 5. CHECKS (read the saved files back from disk)

* Sheet names and order are `Create a Quiz`, then `Answer Key`; row 1 and row 2 match the template exactly.
* Exactly 20 question rows in each file; four non-empty, distinct options; `Option 5` blank; `Correct Answer` an integer 1 to 4; `Time in seconds` equal to `DEFAULT_TIMER`; explanation present.
* The Answer Key has one row per question, matching text, and a correct-answer text equal to the pointed-to option.
* Difficulty counts and the 5/5/5/5 answer spread match Section 3; no run of the same answer longer than 2.
* Word limits hold for every question, choice and explanation (assert in code).
* No question text is shared between the two files.
* Pre-Assessment: every prerequisite has at least 2 questions, and every `Documentation Reference` was verified with HTTP GET today.
* Post-Assessment: every module is covered, or the gap is listed.
* No lab solution or checkpoint content appears.
* Optional smoke test: the Prompt 3 loader (`read_bank` in `<REPO_ROOT>/generic-quiz-app/load_questions.py`) accepts both files.

---

## 6. EXECUTION ORDER

1. Confirm scope and fill in the run parameters.
2. Read the course; read and verify the prerequisite doc pages.
3. Write `questions.json` and validate it in code.
4. Build both workbooks from copies of the template and read them back (Section 5).
5. Copy both files to `COURSE_FILES_DIR` and confirm size and MD5.

## 7. FINAL REPORT

Report: the `COURSE_CODE`; each file with its path; the difficulty and answer-spread counts; questions per module (Post) and per prerequisite area (Pre); modules with no question and why; documentation URLs verified; checks run with results; and that a real Wayground import has not been tested.
