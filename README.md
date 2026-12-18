# dbrx_generic_study_toolkit

Four independent prompts that turn a Databricks Academy course folder into a study pack and a live quiz. Run them in order, or run only the ones you need.

| Prompt | What it does | Output |
| --- | --- | --- |
| `Prompt_1_Course_Infographic_and_Summary.md` | Reads the course and builds an icon-first infographic and a summary page. Documentation links are hyperlinks in the page (no QR codes). | `<CODE>_Course_Infographic.png`, `<CODE>_Course_Summary.html` |
| `Prompt_2_Pre_Post_Assessments.md` | Writes 20 Pre (prerequisites) and 20 Post (course content) questions in the Wayground template (`Wayground Assessment Template.xlsx`, repo root), Excel only. | `<CODE>_Pre_Assessment.xlsx`, `<CODE>_Post_Assessment.xlsx` |
| `Prompt_3_Quiz_App_and_Dashboard.md` | Course agnostic. Inputs: the two workbooks and a parameters file (`<CODE>_quiz_parameters.json`, generated from `generic-quiz-app/quiz_parameters.template.json`). Creates the quiz schema and tables, loads the questions, generates and deploys the live quiz app, and creates a host-only dashboard (Leaderboard, Live quiz pulse). | UC tables, `<CODE>_quiz_app/`, app `<code>-quiz`, dashboard `<CODE> Quiz Results` |
| `Prompt_4_Cleanup.md` | Course agnostic. Shows an inventory, asks for confirmation, then removes the app, dashboard, a course's rows and optionally the schema. | Nothing left behind, as confirmed |

## Folders

* `Wayground Assessment Template.xlsx`: the Wayground import template, used by Prompt 2. Read only.
* `generic-quiz-app/`: the template folder for Prompt 3 (see its `README.md`): app, bundle and table templates, table DDL, loader, dashboard template. Read only.
* `archive/`: the earlier single master prompts (`Master_Prompt.md` v2.4, `Master_Prompt_v3.md` v3.2). Kept for history; the four prompts replace them.

Course files go to `<COURSE_ROOT>/Study Pack/<CODE>_course_files/`, next to `<CODE>_quiz_app/` and the dashboard.

## Who can see what

Participants use only the app page `/`. The host page, the host API and the dashboard are for the emails in `HOST_EMAILS` only. Participants get no results page.

## Known limit

Creating a Databricks App can be refused for an agent session (`Invalid delegation claim present in Ctx`). Prompt 3 then hands you the `databricks bundle` commands to run yourself.
