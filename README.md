# Course deliverables templates – v1

Template version: v1 (saved 2026-12-11 from the tested, deployed app `get-started-genai-quiz`, course "Get Started with Databricks for Generative AI").
Used by: Master_Prompt_Course_Deliverables.md, Part 4 (quiz app) and Notebook 4, Section 4 (final results report).

## Contents
| File | Use | Course-specific values |
|---|---|---|
| quiz_app/app.py | Quiz app (Flask, host and participant pages inline). Copy unchanged. | none (reads app.yaml env vars) |
| quiz_app/requirements.txt | Python dependencies. Copy unchanged. | none |
| quiz_app/app.yaml.template | Copy to `app.yaml` and replace the placeholders. | {{COURSE_TITLE}}, {{PRE_BANK_FOLDER}}, {{POST_BANK_FOLDER}}, {{HOST_EMAILS}} |
| cleanup/report_functions.py | Notebook 4 cell "Results export and report functions" (Excel export + charted HTML report + anonymized copy + validation). Paste as one cell after "Connect and inventory". | none (uses the notebook's config globals) |

## Placeholders
- {{COURSE_TITLE}}: COURSE_TITLE detected in Section 0A
- {{PRE_BANK_FOLDER}} / {{POST_BANK_FOLDER}}: workspace paths without the /Workspace prefix
- {{HOST_EMAILS}}: comma-separated instructor emails (blank lets anyone host)

## Checks to run after copying (about 30 s)
1. No `{{` left in app.yaml.
2. Local test: import app.py with the env vars set, render `/` and `/host`, parse both pages' JavaScript, load both bank folders, run a simulated session (join, answer, reveal).
3. After deploy: app RUNNING, log line "Lakebase schema quiz is ready", tables quiz.quiz_sessions / quiz_attempts / quiz_responses exist.

## Known v1 limitations (documented in Part 4)
Participants are matched by the name they type (sign-in email is not stored); no host Pre vs Post panel; unanswered questions get no response row; no early reveal when everyone has answered; live state is in memory on a single app instance.

## Versioning
Never edit v1 in place. Save an improved app as v2/ and update TEMPLATES_FOLDER in the master prompt. Record which version each course used in its delivery report.
