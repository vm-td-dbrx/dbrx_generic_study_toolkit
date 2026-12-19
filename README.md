# dbrx_generic_study_toolkit

Four independent prompts that turn a Databricks Academy course folder into a study pack and a live quiz. Run them in order, or run only the ones you need.

| Prompt | What it does | Output |
| --- | --- | --- |
| `Prompt_1_Course_Infographic_and_Summary.md` | Reads the course and builds an icon-first infographic and a summary page. Documentation links are hyperlinks in the page (no QR codes). | `<CODE>_Course_Infographic.png`, `<CODE>_Course_Summary.html` |
| `Prompt_2_Pre_Post_Assessments.md` | Writes 20 Pre (prerequisites) and 20 Post (course content) questions in the Wayground template (`Wayground Assessment Template.xlsx`, repo root), Excel only. | `<CODE>_Pre_Assessment.xlsx`, `<CODE>_Post_Assessment.xlsx` |
| `Prompt_3_Quiz_Schema_and_App_Folder.md` | Course agnostic. Inputs: the two workbooks and a parameters file (`<CODE>_quiz_parameters.json`, generated from `generic-quiz-app/quiz_parameters.template.json`). Creates the quiz schema and tables, loads the questions, and generates the quiz app folder. It does not run or deploy the app and does not create a dashboard. | UC tables with the questions, `<CODE>_quiz_app/` |
| `Prompt_4_Cleanup.md` | Course agnostic. Shows an inventory, asks for confirmation, then removes the app, dashboard, a course's rows and optionally the schema. | Nothing left behind, as confirmed |

## Folders

* `Wayground Assessment Template.xlsx`: the Wayground import template, used by Prompt 2. Read only.
* `generic-quiz-app/`: the template folder for Prompt 3 (see its `README.md`): app, bundle and table templates, table DDL, loader, dashboard template. Read only.
* `archive/`: the earlier single master prompts (`Master_Prompt.md` v2.4, `Master_Prompt_v3.md` v3.2). Kept for history; the four prompts replace them.

Generated output is not kept in this repo. By default it goes to `<COURSE_ROOT>/Study Pack/<CODE>_course_files/`, next to `<CODE>_quiz_app/`. To keep it in Git, use the packs repo below.

## Keeping course output in Git (packs repo)

This repo stays generic: prompts and templates only, so a clone or pull never brings any course's files. Generated study packs go to a separate private repo, `dbrx_study_pack` (https://github.com/vm-td-dbrx/dbrx_study_pack), with one folder per course:

```
dbrx_study_pack/
  README.md                      course index
  <CODE>/
    <CODE>_course_files/         Prompt 1 and 2 output + <CODE>_quiz_parameters.json (Prompt 3)
    <CODE>_quiz_app/             Prompt 3 app folder: app.py, requirements.txt, app.yaml, databricks.yml
```

Workflow for a new course:
1. Clone both repos as Git folders in your workspace: this toolkit (the prompts and templates) and `dbrx_study_pack` (once; pull to update).
2. Run Prompts 1 and 2 with `STUDY_PACK_DIR` set to `<packs repo>/<CODE>/`. The outputs land in `<CODE>_course_files/`.
3. Run Prompt 3 with the same `STUDY_PACK_DIR`. It reads the two workbooks from `<CODE>_course_files/`, generates `<CODE>_quiz_parameters.json` there (from `generic-quiz-app/quiz_parameters.template.json`) creates the quiz schema and tables, loads the questions, and generates the app folder `<CODE>_quiz_app/`. It does not run or deploy the app. `REPO_ROOT` is this toolkit's folder.
4. Deploy yourself when you are ready, from `<CODE>/<CODE>_quiz_app/`: `databricks bundle validate`, `databricks bundle deploy`, `databricks bundle run quiz_app`, then grant the app's service principal access to the quiz schema. Prompt 3 lists these steps in its final report. A dashboard is not created; the dashboard template stays in `generic-quiz-app/` for a later step.
5. Commit and push only the new `<CODE>/` folder, and add a row to the packs repo README.
6. When the course is over, run Prompt 4 for cleanup. It never deletes the course files or the parameters file, so the pack stays in Git.

Keep the packs repo private: the workbooks hold the answers, and the parameter and bundle files hold instructor emails and a warehouse ID.

## Course codes: track plus short code

`COURSE_CODE` is `<TRACK>_<SHORT>`, so a pack says which learning path it belongs to: `GENAI_DMAD`. Tracks: `GENAI` (generative AI), `DE` (data engineering), `DA` (data analyst), `ML` (machine learning), `SP` (Spark); other tracks can be added with a short uppercase token. The code is the prefix of every file, the `course_code` of every table row, the pack folder name, the dashboard name (`GENAI_DMAD Quiz Results`) and, in lowercase with hyphens, the app name (`genai-dmad-quiz`). Filter a track in SQL with `course_code LIKE 'GENAI\_%'`. Use the same code in Prompts 1 to 4.

## Who can see what

Participants use only the app page `/`. The host page and the host API are for the emails in `HOST_EMAILS` only, enforced by the app once you deploy it. Participants get no results page.

## Known limit

Prompt 3 does not deploy the app. If you ask an agent session to deploy it, creating a Databricks App can be refused (`Invalid delegation claim present in Ctx`); run the `databricks bundle` commands yourself.
