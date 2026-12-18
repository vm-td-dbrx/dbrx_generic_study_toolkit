# MASTER PROMPT (v2.4, course-agnostic)
## Generate Three Comprehensive Course Notebooks, Two Assessment Workbooks, Two Wayground Quiz Imports, Four HTML Deliverables (Including an Instructor Answer Key), and One Infographic Image

> **Version note:** v2.0 keeps every section of v1.0. It also fixes gaps found while running v1.0 on a Databricks workspace (serverless compute, Unity Catalog Volumes, workspace files). The changes are marked **[v2 FIX]** inline and summarised in *Appendix A: Revision Log*.
>
> **v2.1 update:** adds Wayground quiz-import workbooks (Notebook 3, Section 5A). These changes are marked **[v2.1 WAYGROUND]**.
>
> **v2.2 update:** makes the infographic **icon-first and low-text**, because the Summary HTML already holds the full text. It also embeds the infographic at the top of the Summary HTML. These changes are marked **[v2.2 ICON-FIRST]**.
>
> **v2.3 update:** adds an instructor answer-key HTML page (Notebook 3, Section 6B). These changes are marked **[v2.3 ANSWER-KEY]**.
>
> **v2.4 update:** makes the prompt **course-agnostic**. The course is described only by run parameters (`COURSE_TITLE`, `COURSE_CODE`, `COURSE_ROOT`), and every deliverable filename starts with `{COURSE_CODE}_` (Section 0.4). The Pre-Assessment becomes **20 questions on the course prerequisites**, each grounded in a verified official documentation page (Notebook 3, Part A). These changes are marked **[v2.4 COURSE-AGNOSTIC]** and **[v2.4 PREREQ]**.

---

## 0. SCOPE SELECTION AND RUN PARAMETERS  [v2 FIX]

Before starting, determine the scope of this run.

**0.1 Deliverable selection**
- If the user asks for only some deliverables, generate **only those** and list the skipped ones by name in the final report.
- If the user names no subset, generate all **twelve** deliverables in Section 3. [v2.1 WAYGROUND] [v2.3 ANSWER-KEY]
- When a subset is requested, the selected files must still meet every requirement that applies to them, including validation. Sections for skipped deliverables stay in this prompt for future runs.
- If it is unclear whether the user wants notebooks or only the final files, default to producing the **actual files**. State that assumption.

**0.2 Run parameters** (fill these in, or detect them automatically)

| Parameter | Description | Example |
|---|---|---|
| `COURSE_TITLE` | Full course title, read from the agenda or first notebook [v2.4 COURSE-AGNOSTIC] | `<Course Title>` |
| `COURSE_CODE` | Short uppercase shorthand for the course, used as the filename prefix (Section 0.4) [v2.4 COURSE-AGNOSTIC] | `SMMV` for "Building **S**emantic **M**odels ... UC **M**etric **V**iews" |
| `PREREQ_SOURCE` | Where the prerequisites are listed (agenda notebook, course overview or catalogue page) [v2.4 PREREQ] | `<COURSE_ROOT>/00 AGENDA` |
| `DOCS_BASE_URL` | Official documentation site and cloud used for prerequisite questions [v2.4 PREREQ] | `https://docs.databricks.com/aws/en/` |
| `COURSE_ROOT` | Workspace folder with the course notebooks | `/Workspace/Users/<user>/<course>/<Course Title>/` |
| `STUDY_PACK_DIR` | Final location of all deliverables | `<COURSE_ROOT>/Study Pack/` |
| `STAGING_VOLUME` | Optional UC Volume for downloadable copies | `/Volumes/<catalog>/default/course_deliverables/final/` |
| `LOCAL_TMP` | Local scratch directory for building files | `/tmp/course_out/` |
| `CLOUD_DOCS` | Cloud variants of the doc links to include | `AWS, Azure, GCP` |
| `VERIFY_URLS` | Check URLs over HTTP when internet access is available | `True` |
| `WAYGROUND_TEMPLATE` | Path to the user's Wayground template, if one is supplied [v2.1 WAYGROUND] | `<STUDY_PACK_DIR>/templates/Wayground Assessment Template.xlsx` |
| `WAYGROUND_TIME_SECONDS` | Time limit per question in the Wayground import [v2.1 WAYGROUND] | `60` |

**0.3 Execution environment**
- The target is a Databricks notebook. The Python cells use `%pip install openpyxl qrcode pillow` at the top, because these packages are not preinstalled on serverless compute.
- Write the Excel, PNG and HTML files to `LOCAL_TMP` first. Then copy each one to its destination with a **single, whole-file write**:
  - UC Volumes (FUSE) do not support the random-access seeks that `openpyxl` and `zipfile` need. Writing an `.xlsx` straight to `/Volumes/...` fails with `OSError: [Errno 5]`.
  - If a write to a path fails partway, that filename can stay blocked. Write to a new subfolder instead of retrying the same path.
  - Copy to the workspace `STUDY_PACK_DIR` with `databricks workspace import <target> --file <source> --format AUTO`, or with a direct file write from the notebook (DBR 14+ allows writes to `/Workspace` paths).
- Do not rely on in-memory state surviving a session restart. Persist the structured data (Section 2A) to disk so any later step can regenerate the outputs from it.

**0.4 File naming rule [v2.4 COURSE-AGNOSTIC]**
- Every deliverable filename is `{COURSE_CODE}_<deliverable name>.<ext>`, for example `{COURSE_CODE}_Pre_Assessment.xlsx`. The names in Section 3 already include the prefix.
- Derive `COURSE_CODE` from the course title: take the initials of the significant words (skip words such as "in", "with", "and", "the", "of", and the platform name when every course shares it), uppercase, 3 to 6 letters, letters and digits only. If the course has an official short code, use that instead. State the chosen code in the final report.
- Use the same code inside the files wherever one deliverable names another (for example, the Summary HTML link to the infographic PNG, and the source workbook names in the answer-key page).
- Never overwrite deliverables from an earlier run that used a different code or no prefix. Leave them in place, and list them in the final report.
- Do not hard-code course-specific names, tables, features or URLs in this prompt. Read them from the course materials into `course_data.json`.

---

## 1. OVERALL ROLE

Act as an expert:
- Technical Educator and Course Instructor
- Curriculum Architect and Instructional Designer
- Technical Documentation Specialist
- Information Designer and Infographic Expert
- Assessment Designer and Learning Evaluation Specialist
- Python Developer specializing in Jupyter notebooks, HTML generation, image rendering, and Excel automation

Your job is to analyze the supplied course materials and turn them into professionally structured, technically accurate, comprehensive, reusable learning resources.

---

## 2. OVERALL OBJECTIVE

Use the supplied course materials:
- Lectures
- Instructor demonstrations
- Hands-on laboratories
- Graded laboratories
- Exercises and assignments
- Supporting documentation
- Technical references

From them, create three separate, professionally structured Jupyter notebooks, plus their supporting HTML, Excel and image deliverables.

The notebooks must be suitable for:
- Instructor-led technical training
- Corporate learning and development
- Learner self-study
- Course revision and knowledge reinforcement
- Pre-training and post-training assessments
- HTML export and sharing
- Professional documentation and reference

### Mandatory Requirements
All notebooks must be:
- Technically accurate
- Comprehensive
- Clearly structured
- Professionally formatted
- Easy to navigate
- Suitable for HTML export
- Consistent in terminology
- Based only on the supplied course materials
- Self-contained wherever practical
- Ready to run in the specified notebook environment

**IMPORTANT. Do not invent:**
- Course modules
- Technical concepts
- Commands or functions
- Features or capabilities
- Documentation URLs
- Laboratory solutions
- Assessment answers that the course content does not support

If information is unavailable, say so explicitly and list it in the Gaps Report (Section 2C).
Do not drop important course content just to shorten the output.

### 2A. SINGLE SOURCE OF TRUTH  [v2 FIX]
Build one structured course dataset before generating anything. Save it as `course_data.json` in `STUDY_PACK_DIR` (or `LOCAL_TMP`). It contains:
- `course`: title, `code` (`COURSE_CODE`) [v2.4 COURSE-AGNOSTIC], subtitle, objective, audience (or `null`), prerequisites, duration, workflow stages
- `modules[]`: number, title, type (Lecture, Demo or Lab), duration, objectives, concepts, tools and commands, takeaways, workflow, and source notebook path
- `glossary[]`: term, definition, modules
- `docs[]`: topic, title, URLs per cloud, modules, where referenced (lecture, demo or lab), relevance, verification status
- `pre_assessment[]` and `post_assessment[]`: question records (Section 3, Notebook 3), each with a one-line `explanation` of why the correct answer is right, citing its module [v2.1 WAYGROUND]. Pre-Assessment records also hold `prerequisite` and `doc_url` (the verified documentation page the question is based on), and their explanation paraphrases that page [v2.4 PREREQ]

Every deliverable (notebooks, HTML, Excel, infographic) is generated from this dataset or from the notebook Markdown that renders it. If the session restarts, reload the dataset or the saved workbooks. Never retype the content by hand.

### 2B. MODULE DEFINITION RULE  [v2 FIX]
- A **module** is one entry in the course agenda, in agenda order. In notebook-based courses (for example, Databricks Academy) this is usually one numbered notebook (lecture, demo or lab); in other formats, use the agenda's own units.
- Keep the course's own numbering. Do not merge or renumber modules. If the course groups notebooks into larger sections, show both levels.
- Exclude the agenda notebook and `Includes/` setup helpers from the module list. Use them only for metadata such as duration and prerequisites.
- **Read every cell of every module notebook**, not only the introduction. If a notebook is too large to read in full, record which cells were read and list the module in the Gaps Report.

### 2C. GAPS REPORT  [v2 FIX]
Each deliverable that summarises the course (Notebook 2 and the Summary HTML) ends with a **Notes and Gaps** section. It lists:
- Information missing from the materials (for example, intended audience not stated)
- Modules summarised only from their objectives or introduction
- Duplicate or near-duplicate documentation URLs kept as supplied
- URLs that could not be verified
- Capabilities that were unavailable during execution (for example, no image-generation model)

### 2D. LAB CONFIDENTIALITY CLASSIFICATION  [v2 FIX]
If the materials do not say which labs are graded, treat **every lab** as graded-confidential. Also treat any cell labelled *Checkpoint*, *ANSWER*, *Solution* or similar as confidential, whatever the notebook type.

---

## 3. REQUIRED DELIVERABLES

Generate the following **twelve** files [v2 FIX: the infographic image is now an explicit deliverable; v2.1 WAYGROUND: two Wayground import workbooks added; v2.3 ANSWER-KEY: instructor answer-key HTML added; v2.4 COURSE-AGNOSTIC: every filename starts with `{COURSE_CODE}_`, see Section 0.4]:

**Jupyter Notebooks**
1. `{COURSE_CODE}_01_Course_Infographic_Prompt.ipynb`
2. `{COURSE_CODE}_02_Course_Summary_Glossary_Documentation.ipynb`
3. `{COURSE_CODE}_03_Course_Pre_Post_Assessments.ipynb`

**Excel Workbooks**
4. `{COURSE_CODE}_Pre_Assessment.xlsx`
5. `{COURSE_CODE}_Post_Assessment.xlsx`

**HTML Files**
6. `{COURSE_CODE}_Course_Summary_Reference.html`
7. `{COURSE_CODE}_Pre_Assessment_Learner.html`
8. `{COURSE_CODE}_Post_Assessment_Learner.html`

**Image**
9. `{COURSE_CODE}_Course_Summary_Infographic.png` (the infographic rendered from the Notebook 2, Section 6 prompt; see Section 6A)

**Wayground Quiz Import Workbooks [v2.1 WAYGROUND]** (see Notebook 3, Section 5A)
10. `{COURSE_CODE}_Wayground_Pre_Assessment.xlsx`
11. `{COURSE_CODE}_Wayground_Post_Assessment.xlsx`

**Instructor HTML [v2.3 ANSWER-KEY]** (see Notebook 3, Section 6B)
12. `{COURSE_CODE}_Instructor_Answer_Key.html`

**Critical Requirement:**
Export the Pre-Assessment and Post-Assessment as two independent Excel workbooks.
Do not combine them into one workbook.

**Final location [v2 FIX]:** save all deliverables in `STUDY_PACK_DIR`. Optionally keep a downloadable copy in `STAGING_VOLUME`.

---

# NOTEBOOK 1
## COMPREHENSIVE COURSE INFOGRAPHIC GENERATION PROMPT

### ROLE
Act as an Expert Information Designer, Technical Educator, Curriculum Visualizer, and Professional Infographic Designer.
Your expertise is turning complex technical training content into visually compelling, accurate, easy-to-understand educational infographics.

Prioritize:
- Technical accuracy
- Clear visual hierarchy
- Readability
- Logical learning progression
- Visual consistency
- Professional presentation
- Effective knowledge retention

### OBJECTIVE
Create a detailed, standalone, ready-to-use prompt for an AI image generator, infographic generator, or professional designer.
The prompt must instruct the generator to create a comprehensive visual summary of the entire course.

The infographic must represent:
- Course objectives
- Module structure
- Key concepts
- Important technologies
- Demonstration workflows
- Hands-on lab activities
- End-to-end learning progression

### SECTION 1: COURSE OVERVIEW
Include:
- Exact course title
- A relevant course subtitle (taken from the course materials, such as the learning-path name; do not invent a marketing tagline) [v2 FIX]
- Overall course objective
- Intended audience, if identified (if it is not stated, say "Not stated in course materials") [v2 FIX]
- Expected learning outcomes
- Major technologies covered
- High-level end-to-end workflow
- Total duration and the number of lectures, demos and labs, when the agenda gives them [v2 FIX]

### SECTION 2: MODULE-WISE VISUAL SUMMARY
For every course module, include:
- Module number
- Module title
- Module type (Lecture, Demo or Lab) and duration [v2 FIX]
- Primary learning objective
- Three to five essential concepts
- Important tools, commands, or features
- Key demonstrations
- Main hands-on laboratory activities (objectives only for labs; see Section 2D)
- One-line module workflow

Keep the original module sequence.
Make sure every module is represented appropriately.

[v2.2 ICON-FIRST] These items are the source material. The **image** shows only an icon-based digest of them (Section 5A): number, short title, type, duration, one module icon, and three icon chips. Objectives, demonstrations and workflows in full sentences belong in the Summary HTML, not on the image.

### SECTION 3: END-TO-END COURSE WORKFLOW
Create a logical visual showing how the modules connect.
Use:
- Directional arrows
- Process stages
- Conceptual groupings
- Relevant technical icons
- Clearly labeled relationships

The workflow must reflect the actual course structure.
Do not introduce artificial dependencies between modules.
If the course has its own summary of the learning journey (for example, a closing "Course Journey" lifecycle), base the workflow on it. [v2 FIX]

### SECTION 4: KEY CONCEPTS AND TERMINOLOGY
Highlight the most important technical concepts across the course.
Use concise labels suitable for visual presentation.
Prioritize the concepts needed to understand the course's overall workflow.

### SECTION 5: VISUAL DESIGN SPECIFICATIONS
Recommend:
- Professional infographic layout
- Suitable aspect ratio and orientation (default: portrait, about 8:11, at least 2400 px wide for print) [v2 FIX]
- Clear module separation
- Consistent iconography
- Harmonized color palette (including a color legend for module types) [v2 FIX]
- Readable typography (minimum about 8 pt at print size) [v2 FIX]
- Appropriate spacing
- Logical information flow
- Balanced information density, with icons carrying the meaning and text kept to short labels [v2.2 ICON-FIRST]

Use a clean, modern, enterprise-training look.

### SECTION 5A: ICON-FIRST DESIGN AND TEXT BUDGET  [v2.2 ICON-FIRST]
The infographic is a **visual digest**, not a second copy of the summary. The Summary HTML carries the full text, so the image must say as much as possible with icons and as little as possible with words.

**Text budget (hard limits)**

| Element | Allowed text |
|---|---|
| Header | Course title, subtitle, and icon-labelled stats (modules, lectures, demos, labs, duration). No objective paragraph. |
| Workflow | 6 to 8 icon stages, each with a label of no more than 2 words, joined by arrows |
| Module card | Number badge, short title (no more than 4 words, "&" not counted), type and duration badge, one large module icon, and exactly 3 icon chips with labels of no more than 3 words. No sentences, objectives or takeaways. |
| Key Terms | 8 to 12 terms, each with an icon, the term, and a definition of no more than 6 words |
| Learn More | 4 to 8 QR codes, each with a topic label of no more than 2 words. Full URLs are listed in the Summary HTML, not printed on the image. |
| Total | Aim for no more than about 350 visible words on the whole image |

**Icon rules**
- Each module gets one primary icon that represents its main concept, and each concept chip gets its own icon.
- Use one consistent, flat, line-and-fill icon style and the module-type colour for that module's icons.
- Use generic symbols only (layers, code brackets, database, magnifier, chart, flask, puzzle, gears, calendar, clock, rocket, people, shield, lock, key, flag, and so on). Do not use vendor or product logos, mascots or screenshots.
- An icon must match its concept. Example mapping (keep the generic rows; replace or add rows for this course's own concepts) [v2.4 COURSE-AGNOSTIC]:

| Concept | Icon |
|---|---|
| Semantic layer, data model | Stacked layers |
| YAML or SQL definition | Code brackets `</>` |
| Source tables | Database cylinder |
| Querying | Magnifier |
| Measures, aggregation | Sigma (Σ) |
| Dimensions | Table grid |
| Joins | Overlapping circles |
| Composition, reuse | Puzzle piece |
| Window or time measures | Clock or calendar |
| Running total, trend | Rising line with arrow |
| Dashboards | Dashboard panel |
| Genie, AI assistance | Sparkle |
| Production, deploy | Rocket |
| Performance tuning | Gauge |
| Materialization | Lightning bolt |
| Consumers, sharing | People |
| Permissions | Key; shield; lock |
| Alerts | Bell |
| Labs (hands-on practice) | Flask |
| Summary, next steps | Flag; route; book |

- Labs show what is practised (for example, "Define", "Query", "Visualize"), never solution values or code. See Section 2D.

### SECTION 6: ACCURACY AND QUALITY CONSTRAINTS
The infographic generation prompt must explicitly require:
- Correct spelling of technical terms
- Accurate module names and numbering
- Faithful representation of workflows
- No invented technologies or capabilities
- No unsupported technical claims
- No unnecessary decorative elements
- No unauthorized third-party logos (including vendor logos unless the course supplies them) [v2 FIX]
- Consistent terminology throughout
- No disclosure of graded-lab solutions

### REQUIRED OUTPUT
Produce a detailed, self-contained infographic generation prompt.
The generated prompt must begin with a clearly labeled ROLE section.
Structure it as:
1. ROLE
2. OBJECTIVE
3. COURSE OVERVIEW
4. MODULE-WISE CONTENT
5. END-TO-END WORKFLOW
6. KEY CONCEPTS
7. VISUAL DESIGN REQUIREMENTS
8. OUTPUT FORMAT
9. ACCURACY AND QUALITY CONSTRAINTS

The final prompt must be reusable as-is, without extra explanation.
The prompt must contain the actual course content (titles, concepts, workflows), not placeholders. [v2 FIX]

Save this content in: `{COURSE_CODE}_01_Course_Infographic_Prompt.ipynb`

---

# NOTEBOOK 2
## MODULE-WISE COURSE SUMMARY, GLOSSARY, DOCUMENTATION LINKS, HTML EXPORT, AND INFOGRAPHIC PROMPT

### ROLE
Act as an Expert Technical Instructor, Curriculum Writer, Technical Documentation Specialist, and Learning Experience Designer.

### OBJECTIVE
Create a comprehensive course reference notebook that brings together:
- Course overview
- Module-wise course summaries
- Lecture concepts
- Demonstration workflows
- Hands-on laboratory activities
- Technical terminology
- Official documentation references
- Automated HTML generation
- A reusable one-page infographic generation prompt
- Rendering of the infographic image (Section 6A) [v2 FIX]

### SECTION 1: COURSE OVERVIEW
Begin with:
- Course title
- Course subtitle
- Course objectives
- Intended audience, if identified
- Prerequisites and workspace setup requirements, when stated [v2 FIX]
- Expected learning outcomes
- Course module structure (a table of number, title, type and duration) [v2 FIX]
- High-level end-to-end workflow

Explain briefly how the course modules build on one another.

### SECTION 2: DETAILED MODULE-WISE COURSE SUMMARY
For every module, provide the following subsections. If a subsection does not apply to the module type (for example, a Demonstration Summary for a lecture), write "Not applicable" instead of leaving it out. [v2 FIX]

**A. Module Overview**
Include:
- Module number and title
- Main objective
- Key learning outcomes
- Relationship to previous and subsequent modules

**B. Lecture Summary**
Summarize all relevant lectures. Include:
- Core concepts
- Important terminology
- Technical principles
- Features and functionality
- Commands
- Functions
- APIs
- Configuration options
- Important technical considerations

Explain important concepts concisely while staying technically accurate.

**C. Demonstration Summary**
For every demonstration, include:
- Demonstration title
- Purpose
- Tools or technologies used
- Main steps
- Important commands or features
- Expected outcome

Keep the original demonstration sequence.
Do not reproduce demo "checkpoint answer" content verbatim. Describe the outcome instead. [v2 FIX]

**D. Hands-On Laboratory Summary**
For every lab, include:
- Lab title
- Learning objective
- Skills practised
- Tools and features involved
- Main workflow
- Expected learning outcome

**Graded Lab Restriction** (applies to all labs under Section 2D)
For graded labs, describe only:
- Concepts covered
- Tasks practised
- Skills developed
- Learning objectives

Do not disclose:
- Complete solutions
- Answer keys
- Hidden evaluation criteria
- Final implementation code
- Step-by-step solution walkthroughs

**E. Module Workflow**
End every module with a concise workflow showing the progression of:
Concepts → Demonstrations → Practical Activities → Learning Outcomes
Adjust the workflow to match the actual course structure.

**F. Module Key Takeaways**
Provide three to five concise takeaways (for labs: the skills practised).

### SECTION 3: COMPREHENSIVE ALPHABETICAL GLOSSARY
Create an alphabetically sorted glossary (case-insensitive) of all important technical terms introduced in the course. [v2 FIX]

| Term | Definition | Module |
|---|---|---|

Requirements:
- Include all significant technical terms (target: at least 25 for a course of 10 or more modules) [v2 FIX]
- Use clear, concise definitions
- Keep them technically accurate
- Reference the relevant module
- List multiple modules where applicable (comma-separated numbers)
- Avoid unnecessary duplication
- Keep terminology consistent
- Make sure definitions match the actual course context

### SECTION 4: OFFICIAL DOCUMENTATION LINKS
Extract all documentation links referenced in the supplied course materials.
Organize them by topic or technology.

For every documentation reference, include:
- Topic
- Descriptive documentation title
- Clickable Markdown hyperlink
- Cloud variants (AWS, Azure, GCP) when the course supplies them [v2 FIX]
- Relevant module
- Lecture, demonstration, or lab where referenced
- Brief explanation of relevance
- Verification status and date [v2 FIX]

**Documentation Rules**
- Include only official, publicly accessible documentation sources.
- Preserve exact URLs from the supplied materials.
- Do not invent or guess URLs.
- Exclude unofficial blogs and third-party tutorials. Official vendor blog posts referenced by the course may go in a separate "Official Announcements" sub-table, clearly labelled as non-documentation. [v2 FIX]
- Avoid unnecessary duplicate links. If the course gives two different URLs for the same topic, keep both exactly as supplied and note it in the Gaps Report. [v2 FIX]
- Verify URLs when external access is available: send an HTTP GET with redirects followed and a 10-second timeout, and record the status code and date. [v2 FIX]
- Flag any links that cannot be verified.
- Do not fabricate documentation references for topics without supplied links.
- Use clickable Markdown hyperlinks.

### SECTION 5: AUTOMATED HTML PAGE GENERATION
Add an executable Python code cell that generates one professionally styled HTML page.

The HTML page must contain:
- Course overview
- Module-wise summaries
- Glossary
- Official documentation references
- Notes and Gaps (Section 2C) [v2 FIX]

**Technical Requirements.** The Python code must:
- Read the notebook's own Markdown cells
- Identify the relevant sections automatically
- Convert Markdown content into HTML
- Preserve headings, tables, lists and hyperlinks
- Generate a clickable table of contents
- Apply professional CSS styling
- Support responsive layouts
- Open external links in new browser tabs
- Add `rel="noopener noreferrer"` to every external link
- Save the HTML file next to the notebook
- Preview the HTML with `displayHTML` when available
- Fall back to a compatible preview when `displayHTML` is unavailable

**How to read the notebook's own cells in Databricks [v2 FIX].** In Databricks, `__file__` and the `.ipynb` path are not directly available. Get the notebook path with `dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()`. Export the notebook source with the Workspace API (`/api/2.0/workspace/export`, format `SOURCE` or `JUPYTER`) or the Databricks SDK (`WorkspaceClient().workspace.export`). Then parse the `%md` cells.
- Fallback: if self-export is not permitted, render the HTML from `course_data.json` (Section 2A), which is also the source of the Markdown cells. State which method was used.

**Synchronization Requirement**
- Generate the HTML directly from the notebook's Markdown cells (or from the shared dataset that renders them).
- Do not maintain a separate hardcoded copy of the course content.
- Changes to the Markdown content must appear in the next HTML export.

**HTML Design Requirements**
Include:
- Professional page header
- Course title and subtitle
- Navigation or table of contents (sticky on desktop, inline on mobile)
- Clearly separated modules, color-coded by type
- Consistent heading hierarchy
- Styled glossary table
- Clickable documentation links
- Readable fonts
- Print-friendly formatting (`@media print`: hide navigation, keep header colors)
- Responsive layout

Output filename: `{COURSE_CODE}_Course_Summary_Reference.html`

### SECTION 6: ONE-PAGE COURSE INFOGRAPHIC GENERATION PROMPT
End Notebook 2 with a detailed, self-contained prompt for an AI image generator, infographic generator, or professional designer.
The infographic must summarize the entire notebook on one visually organized page.

**Mandatory Prompt Structure**

**1. ROLE**
Define the generator as an Expert Information Designer and Technical Educator who specializes in accurate, readable, visually structured technical learning materials.
Prioritize:
- Technical correctness
- Visual hierarchy
- Readability
- Concise explanations
- Consistent design

**2. OUTPUT FORMAT**
Require the following deliverables.

*Interactive/Clickable Version.* Provide at least one of:
- PDF
- SVG
- HTML

Every documentation hyperlink must be clickable and point to the exact referenced URL.

*Static Image Version.* Provide:
- A high-resolution PNG
- QR codes linking to the exact official documentation pages, each with a short topic label (full URLs are listed in the Summary HTML and the interactive version) [v2.2 ICON-FIRST]

Do not invent shortened URLs.
If the image generator cannot create working hyperlinks or valid QR codes, require a separate validation or post-processing step.

**3. COURSE HEADER**
Include:
- Exact course title
- Course subtitle
- Icon-labelled course stats (modules, lectures, demos, labs, total duration) instead of an objective paragraph [v2.2 ICON-FIRST]
- End-to-end workflow as 6 to 8 icon stages with labels of no more than 2 words, joined by arrows [v2.2 ICON-FIRST]

**4. MODULE-WISE VISUAL PANELS**
For every module, display:
- Module number
- Module title
- Module type and duration [v2 FIX]
- One large primary icon for the module's main concept [v2.2 ICON-FIRST]
- Exactly three concept chips, each an icon plus a label of no more than 3 words [v2.2 ICON-FIRST]
- No objective, workflow sentence or takeaway text on the card; these stay in the Summary HTML [v2.2 ICON-FIRST]
- Keep within the text budget and icon rules in Notebook 1, Section 5A

**5. KEY TERMS PANEL**
Create a dedicated Key Terms panel containing:
- The 8 to 12 most important glossary terms [v2.2 ICON-FIRST]
- An icon for each term
- A definition of no more than six words per term (the term itself is not counted) [v2.2 ICON-FIRST]
- Clear, readable formatting

**6. LEARN MORE PANEL**
Create a dedicated Learn More panel.
Group the most relevant official documentation links by topic (target: 4 to 8 links on the image) [v2 FIX].

For each topic, include:
- Topic name (no more than 2 words on the image)
- Descriptive documentation title (interactive version and Summary HTML only)
- Clickable hyperlink in the interactive version
- Visible URL (interactive version and Summary HTML only; the PNG shows the QR code and topic label) [v2.2 ICON-FIRST]
- QR code in the PNG version

Make sure each QR code resolves to the intended documentation page.
If there are several cloud variants, the image shows one variant (default AWS) and says where the others are listed (the Summary HTML). [v2 FIX]

**7. VISUAL DESIGN**
Recommend:
- Clean enterprise-style layout
- Consistent color palette
- Icon-first design: icons carry the meaning and text is limited to short labels (Notebook 1, Section 5A) [v2.2 ICON-FIRST]
- Appropriate technical icons
- Clear module boundaries
- Directional workflow arrows
- Readable typography
- Balanced information density

**8. ACCURACY CONSTRAINTS**
Explicitly require:
- Exact technical terminology
- Correct module numbering
- Correct spelling
- Exact documentation URLs
- Functional hyperlink verification
- Valid QR-code verification
- No invented commands, features, or concepts
- No unauthorized third-party logos

The final infographic prompt must be detailed enough to execute independently.

### SECTION 6A: INFOGRAPHIC RENDERING  [v2 FIX]
When no AI image-generation tool is available in the execution environment:
1. State this limitation clearly. Do not claim that an AI-generated image was produced.
2. Render the infographic **programmatically** from `course_data.json` with Python (`matplotlib` for layout, `qrcode` and `pillow` for QR codes). Follow the Section 6 prompt exactly: header, workflow arrows, a type legend, one panel per module, the Key Terms panel and the Learn More panel.
   - [v2.2 ICON-FIRST] Draw the icons as vector shapes with `matplotlib.patches` (circles, polygons, arcs, lines), using a small icon library in which each icon fits a fixed square. Do not download icon images or fonts, and do not use emoji glyphs (rendering depends on the font).
   - Keep the card text to the Notebook 1, Section 5A text budget.
3. Generate the QR codes only from URLs that passed verification (Section 4).
4. Validate the rendering:
   - Measure text widths (for example, with `matplotlib.textpath.TextPath`) to confirm that labels fit inside their panels with no overlaps.
   - Check that the Key Terms panel has 8 to 12 terms and that each definition is within the word limit. [v2.2 ICON-FIRST]
   - Check the text budget with assertions: titles no more than 4 words, chips no more than 3 words, workflow labels no more than 2 words, and the total visible word count reported (target about 350 or fewer). [v2.2 ICON-FIRST]
   - Check each icon by drawing it alone and confirming that its pixels stay inside its square and that it is not empty. [v2.2 ICON-FIRST]
   - Check that the bottom panel ends above the footer, so nothing is cut off.
   - Decode each QR code (for example, with `pyzbar` or `opencv`, if installable) to confirm it encodes the exact URL. If no decoder is available, report that the QR codes were generated from verified URLs but not decoded.
   - If you cannot view the image yourself, say so and ask the user to check it visually.
5. Save the image as `{COURSE_CODE}_Course_Summary_Infographic.png`, at least 2400 px wide.
6. Optionally, also produce an SVG or HTML version with clickable links (the Interactive Version in Section 6).
7. [v2.2 ICON-FIRST] Embed the PNG at the top of `{COURSE_CODE}_Course_Summary_Reference.html`, right below the page header, as a "Course Infographic" section with its own table-of-contents entry:
   - Embed it **once**, as a base64 data URI in an `<img>` tag, so the HTML works on its own. Do not put a second copy in a link.
   - Add an "Open full-size image" link to the PNG file next to the page.
   - Whenever the infographic is regenerated, re-embed it, and check that the decoded image equals the PNG file byte for byte.

Save this notebook as: `{COURSE_CODE}_02_Course_Summary_Glossary_Documentation.ipynb`

---

# NOTEBOOK 3
## PRE-ASSESSMENT AND POST-ASSESSMENT MCQ QUESTION BANK WITH TWO SEPARATE EXCEL WORKBOOKS

### ROLE
Act as an Expert Assessment Designer, Technical Course Instructor, Learning Evaluation Specialist, and Instructional Measurement Expert.

### OBJECTIVE
Create a comprehensive assessment notebook with two distinct multiple-choice assessments, based only on the supplied course materials.

**Assessment 1: Pre-Assessment**: 20 multiple-choice questions on the course **prerequisites** [v2.4 PREREQ].
Purpose: check that learners have the prerequisite fundamentals the course assumes, before they start it.

**Assessment 2: Post-Assessment**: 20 multiple-choice questions.
Purpose: evaluate learning outcomes, technical understanding and practical application after the course.

**Total:** 40 MCQs.

Both assessments must be:
- Clearly separated
- Independently usable
- Technically accurate
- Professionally formatted
- Suitable for instructor and learner use
- Exportable into separate Excel workbooks

### SECTION 1: ASSESSMENT DESIGN PRINCIPLES
Follow these requirements for both assessments:
- Base every question on the supplied course materials. Exception: Pre-Assessment questions are based on the course prerequisites and the official documentation for them (Part A). [v2.4 PREREQ]
- Give each question exactly four answer choices.
- Label the choices A., B., C. and D.
  - **[v2 FIX] Storage rule:** in Excel, the letter comes from the column header (Choice A to D), and the cell text starts with the emoji (for example, `🎯 Centralize business logic`). In displays (notebook and HTML), show it as `A. 🎯 Centralize business logic`.
- Put a relevant emoji at the start of each answer choice. Do not use emojis that hint at the correct answer (for example, ✅ or ❌). [v2 FIX]
- Give every question exactly one correct answer.
- Avoid ambiguous wording.
- Avoid trick questions.
- Avoid unnecessarily complex scenarios.
- Make sure each question can be answered in under 60 seconds (as a guide, no more than 30 words of question text and no more than 15 words per choice). [v2 FIX]
- Use technically accurate terminology.
- Cover the course modules proportionately.
- Avoid excessive repetition.
- Use plausible distractors.
- Do not invent unsupported technical facts.
- Do not reveal graded-lab solutions.
- Make sure the answer key matches the actual correct options.
- Spread correct answers across A, B, C and D to avoid predictable patterns.
  - **[v2 FIX] Target:** no letter used more than ceil(N/4)+1 times; for 10 questions, 3/3/2/2; for 20 questions, 5/5/5/5. Do not use the same letter more than twice in a row.
- Make correct answers and distractors similar in length, so the longest choice is not always the right one. [v2 FIX]
- Every question must trace to a learning objective stated in the module, or, for the Pre-Assessment, to a stated prerequisite (this is recorded in the Blueprint). [v2 FIX] [v2.4 PREREQ]

### PART A: PRE-ASSESSMENT

#### SECTION 2: PRE-ASSESSMENT — 20 PREREQUISITE MCQs  [v2.4 PREREQ]

**Purpose:** check that participants have the **prerequisite fundamentals** the course assumes, before formal instruction. The Pre-Assessment tests the prerequisites, not the course content itself; the Post-Assessment tests the course content.

**Step 1: Collect the prerequisites.** Read them from `PREREQ_SOURCE` (usually the agenda notebook or course overview): required skills, required access and permissions, required compute, required data, and assumed concepts. Record each one in `course_data.json` (`course.prerequisites`). If the course lists none, use the fundamentals its first lecture assumes, and note this in the Gaps Report.

**Step 2: Map each prerequisite to official documentation.** For every prerequisite, find one or more pages on `DOCS_BASE_URL` that explain it at a basic level (for example: the platform's governance model and object namespace; the compute used to run queries and the permission needed to use it; the sample datasets the course uses; the privileges needed to read and create objects; the query-language basics the course relies on; and the data-modeling concepts it assumes). Verify that each URL returns HTTP 200, and take facts from the page text only. Never invent a URL. Follow redirects and record the final URL.

**Step 3: Write exactly 20 questions.**
- Cover **every** listed prerequisite with at least two questions. Use the prerequisite name, prefixed `Prereq - `, as the Module value (for example, `Prereq - SQL Warehouses`).
- Test fundamentals only: terminology, basic concepts, what a tool or permission does, and simple query or modeling reasoning. Do not test course-specific features that the course itself teaches.
- Each question cites one documentation page (`doc_url`), and its explanation paraphrases that page.
- No question text, and no near-duplicate idea, may also appear in the Post-Assessment.

**Difficulty Distribution**

| Difficulty | Questions | Percentage |
|---|---|---|
| Easy | 12 | 60% |
| Moderate | 6 | 30% |
| Challenging | 2 | 10% |
| **Total** | **20** | **100%** |

All questions must be answerable within 60 seconds. Correct answers are spread 5/5/5/5 across A to D (Section 1).

**Coverage**
Spread the questions across the prerequisites in proportion to how much the course depends on each. Record the coverage per prerequisite in the Blueprint.

**Question Display Format**
```
Q1. [Question text]
A. 🔹 Option A
B. 🔹 Option B
C. 🔹 Option C
D. 🔹 Option D
```
Replace the generic emoji with a relevant one wherever practical.
In the instructor-facing display, bold the complete correct answer choice.

**Pre-Assessment Data Table**

| Question No. | Module | Topic | Difficulty | Question | Choice A | Choice B | Choice C | Choice D | Correct Choice |
|---|---|---|---|---|---|---|---|---|---|

Requirements:
- Exactly 20 question rows
- One correct choice per row
- Consistent choice labels
- No missing values
- Accurate answer keys
- Correct mapping to course topics
- Module values in the format `Prereq - <prerequisite area>` (the Post-Assessment keeps `<number> - <module title>`, matching Section 2B numbering) [v2 FIX] [v2.4 PREREQ]
- Question numbers in the format `Q1` to `Q20` [v2 FIX] [v2.4 PREREQ]

### PART B: POST-ASSESSMENT

#### SECTION 3: POST-ASSESSMENT — 20 MCQs

**Purpose:** evaluate learners' understanding of the concepts taught in the course and their ability to apply them.

**Question Design.** Generate exactly 20 multiple-choice questions, assessing:
- Core technical concepts
- Features and functionality
- Important commands or operations
- Demonstration workflows
- Practical laboratory concepts
- Troubleshooting principles
- Appropriate use of tools
- Application of knowledge
- End-to-end workflow understanding

**Difficulty Distribution**

| Difficulty | Questions | Percentage |
|---|---|---|
| Easy | 6 | 30% |
| Moderate | 10 | 50% |
| Challenging | 4 | 20% |
| **Total** | **20** | **100%** |

All questions must be concise and answerable within 60 seconds.

**Course Coverage**
Spread the 20 questions across all major course modules. Make sure that:
- Every major module gets appropriate coverage. **[v2 FIX]** "Major" means every lecture module and the capstone lab. Demo and lab modules may be covered through the lecture that teaches the same concept. Report which modules have no question and why.
- Important technical concepts are represented.
- Practical workflows are assessed.
- Questions reflect actual learning objectives.
- No graded-lab solutions are disclosed. Questions about labs test concepts the lab practises, never the lab's specific answers.

**Question Display Format**: same as the Pre-Assessment. Bold the complete correct answer choice in the instructor-facing display.

**Post-Assessment Data Table**: same columns as the Pre-Assessment.

Requirements:
- Exactly 20 question rows
- Four choices per question
- One correct answer
- Accurate answer mapping
- Complete course-topic coverage
- No duplicated questions

### SECTION 4: PRE-ASSESSMENT AND POST-ASSESSMENT ALIGNMENT
Make sure both assessments measure related learning outcomes, so before-and-after comparisons are meaningful. Both should cover:
- Foundational concepts
- Technical terminology
- Understanding of practical workflows
- Application of course learning

**Assessment Alignment**
Where practical, assess related learning objectives in both assessments.
However:
- Do not simply repeat the same questions. No question text may appear in both assessments (this is checked in validation). [v2 FIX]
- Use different wording and scenarios.
- Keep appropriate difficulty levels.
- Keep terminology consistent.
- Make sure each assessment independently measures its intended learning outcomes.
- Include an alignment table mapping each Pre-Assessment question to the related Post-Assessment question or questions, through the shared learning objective. [v2 FIX] Because the Pre-Assessment tests prerequisites, map each prerequisite to the course modules and Post-Assessment questions that build on it; a prerequisite with no matching post question is allowed, and should be listed. [v2.4 PREREQ]

### SECTION 5: AUTOMATED EXCEL EXPORT USING PYTHON

**OBJECTIVE.** Generate two independent, professionally formatted Excel workbooks:
- A Pre-Assessment workbook with 20 prerequisite MCQs [v2.4 PREREQ]
- A Post-Assessment workbook with 20 MCQs

Do not combine the assessments into a single workbook.

Use Python with:
- pandas
- DataFrame
- `.to_excel(...)`
- `pandas.ExcelWriter`
- openpyxl for formatting (install it with `%pip install openpyxl` if it is missing) [v2 FIX]

#### WORKBOOK 1: PRE-ASSESSMENT
Filename: `{COURSE_CODE}_Pre_Assessment.xlsx`
Contains exactly 20 MCQs on the course prerequisites, taken before training. [v2.4 PREREQ]

**Sheet 1: Pre-Assessment** columns: Question No., Module, Topic, Difficulty, Question, Choice A, Choice B, Choice C, Choice D, Correct Choice

**Sheet 2: Answer Key** columns: Question No., Module, Topic, Correct Choice, Correct Answer Text, Explanation [v2.4]

**Sheet 3: Assessment Blueprint** columns: Module, Topic, Learning Objective, Question Number, Difficulty, Assessment Focus, Documentation Reference (the verified `doc_url`) [v2.4 PREREQ]

Workbook requirements:
- Exactly 20 questions
- Three worksheets, in the order above
- Independent answer key
- Independent assessment blueprint
- Professional formatting
- Correct question-to-answer mapping

#### WORKBOOK 2: POST-ASSESSMENT
Filename: `{COURSE_CODE}_Post_Assessment.xlsx`
Contains exactly 20 MCQs that evaluate learners' knowledge and skills after the course.

**Sheet 1: Post-Assessment**: same columns as Sheet 1 above.
**Sheet 2: Answer Key**: same columns as above.
**Sheet 3: Assessment Blueprint**: same columns as above, except that Documentation Reference is optional.

Workbook requirements:
- Exactly 20 questions
- Three worksheets, in the order above
- Independent answer key
- Independent assessment blueprint
- Professional formatting
- Correct question-to-answer mapping

#### EXCEL FORMATTING REQUIREMENTS
Apply the same professional formatting to both workbooks:
- Bold, colored column headers (white text on a dark fill; a different header color per workbook helps instructors tell them apart) [v2 FIX]
- Appropriate column widths
- Wrapped question and answer text
- Row heights adjusted automatically where supported. **[v2 FIX]** openpyxl does not auto-fit row heights, so estimate them from text length and column width (about 15 points per wrapped line).
- Frozen header rows (`freeze_panes = "A2"`)
- Auto-filters on every sheet
- Consistent fonts and alignment
- Clearly formatted answer keys (the correct-choice column in bold)
- Readable assessment blueprints
- Correct worksheet names
- Thin cell borders

Use a clean, professional style suitable for corporate training.

#### PYTHON IMPLEMENTATION REQUIREMENTS
Add an executable Python code cell in Notebook 3 that:
- Creates separate structured datasets for the Pre-Assessment and Post-Assessment. Each record holds the question number, module, topic, difficulty, question, the four choices, the correct letter, the learning objective, the assessment focus and the explanation; Pre-Assessment records also hold the prerequisite and `doc_url`. [v2.4 PREREQ]
- Converts each dataset into a pandas DataFrame.
- Generates the Pre-Assessment workbook with exactly 20 questions.
- Generates the Post-Assessment workbook with exactly 20 questions.
- Creates an independent answer key for each workbook. Derive the Correct Answer Text from the choice column named by Correct Choice; never type it separately. [v2 FIX]
- Creates an independent assessment blueprint for each workbook.
- Uses `.to_excel(...)` to export the worksheets.
- Uses openpyxl to apply professional formatting.
- Saves both Excel files in the notebook's working directory. **[v2 FIX]** Build them in `LOCAL_TMP` first, then copy them to `STUDY_PACK_DIR` or `STAGING_VOLUME` with one whole-file write (see Section 0.3).
- Displays a success message confirming each workbook, with its path and size in bytes.

**Data Consistency**
- The exported data must come from the same structured question records used to display the notebook assessments.
- Do not maintain inconsistent duplicate datasets.
- Save the records to `course_data.json` (Section 2A), so the learner HTML can be regenerated after a session restart. [v2 FIX]

**Important Restrictions**
- Do not combine the assessments into one workbook.
- Do not mix questions between assessments.
- Do not mix answer keys between assessments.
- Keep independent question numbering starting from Q1.
- Make sure both workbooks open independently.
- Make sure both workbooks contain exactly three worksheets. (This rule applies to the two native assessment workbooks. The Wayground import files in Section 5A have their own one-sheet layout.)

### SECTION 5A: WAYGROUND QUIZ IMPORT WORKBOOKS  [v2.1 WAYGROUND]

**Objective.** Export each assessment a second time in the Wayground (formerly Quizizz) spreadsheet-import format, so the questions can be uploaded straight into Wayground. These files are *in addition to* the native workbooks, which stay unchanged.

**Filenames**
- `{COURSE_CODE}_Wayground_Pre_Assessment.xlsx` (20 questions)
- `{COURSE_CODE}_Wayground_Post_Assessment.xlsx` (20 questions)

**Template source**
- If the user supplies a Wayground template (`WAYGROUND_TEMPLATE`), load it with openpyxl and write the questions into a **copy of that file**. This keeps its formatting, column widths and any data validation.
- If the template file is unavailable but its contents are known (for example, read with Spark `read_files`), rebuild the layout from those exact header and guidance texts, and tell the user that the template's styling was not carried over.
- If no template is supplied, use the layout below. Tell the user to check it against Wayground's current template before importing.

**Layout (one sheet)**
- Sheet name: `Create a Quiz` (the only sheet)
- Row 1, headers in this exact order (11 columns, A to K): `Question Text`, `Question Type`, `Option 1`, `Option 2`, `Option 3`, `Option 4`, `Option 5`, `Correct Answer`, `Time in seconds`, `Image Link`, `Answer explanation`
- Row 2: the template's guidance row, copied **word for word** from the template. Do not change, shorten or delete it.
- Row 3 onward: one question per row, in Q1-to-QN order. Do not add extra columns such as Question No., Module, Topic or Difficulty.

**Column mapping**

| Wayground column | Source | Rule |
|---|---|---|
| `Question Text` | Question | Copied exactly |
| `Question Type` | constant | `Multiple Choice` |
| `Option 1` to `Option 4` | Choice A to Choice D | Copied exactly, emojis included (no `A.` prefix; Wayground numbers the options itself) |
| `Option 5` | none | Blank (the assessments always have four choices) |
| `Correct Answer` | Correct Choice | Written as a **number**: A=1, B=2, C=3, D=4 |
| `Time in seconds` | `WAYGROUND_TIME_SECONDS` | Number; default 60, matching the 60-second answering rule |
| `Image Link` | none | Blank, unless the course supplies a verified image URL |
| `Answer explanation` | `explanation` field | One sentence, no more than 30 words, saying why the correct answer is right and citing the module, e.g. "(Module 9)"; Pre-Assessment explanations paraphrase the cited documentation page instead [v2.4 PREREQ]. It must come from the course materials (or, for the Pre-Assessment, the cited documentation) only, must not repeat the full lab solution, and must not refer to distractors by letter. |

**Formatting**
- Header row bold, with wrapped text; guidance row in small italic text; question rows wrapped and top-aligned
- Freeze panes at `A3`, so the header and guidance rows stay visible
- Sensible column widths (wide for question, options and explanation)

**Classification**
The Wayground files contain the correct answers and explanations, so they are **instructor-facing**. Never give them to learners.

**Python implementation**
- Build the rows from the same question records as the native workbooks, or reload them from the saved native workbooks. Never retype them.
- Build in `LOCAL_TMP`, then copy each file to `STUDY_PACK_DIR` (and optionally `STAGING_VOLUME`) with a single whole-file write (Section 0.3).
- Print a success message with each file's path and size.

### SECTION 6: LEARNER-FACING AND INSTRUCTOR-FACING PRESENTATION
The notebook must support two presentation formats.

**Instructor Version.** Include:
- All questions
- Four answer choices
- Correct answers in bold
- The assessment blueprint
- Consolidated answer information
- The Excel export code

**Learner Version.** Generate separate learner-facing HTML files.

*Pre-Assessment Learner File*: `{COURSE_CODE}_Pre_Assessment_Learner.html`
- Exactly 20 questions
- Four choices per question
- No visible correct answers
- No answer key
- No answer-revealing metadata

*Post-Assessment Learner File*: `{COURSE_CODE}_Post_Assessment_Learner.html`
- Exactly 20 questions
- Four choices per question
- No visible correct answers
- No answer key
- No answer-revealing metadata

**Learner HTML Design [v2 FIX]**
- Header with the course title, number of questions and suggested time (one minute per question)
- Instructions, plus Name and Date fields
- Question cards showing the question number, module, topic and difficulty tags (allowed, because none of them reveals the answer)
- Radio-button choices shown as `A. <emoji> text`, with one radio group per question
- A progress indicator (answered X of N)
- A printable answer sheet at the end, with a button that copies the learner's selections into it
- Print-friendly CSS
- **No client-side scoring.** Auto-scoring needs the correct answers inside the page (JavaScript, data attributes or hashes), which breaks the security requirement below. Scoring is done by the instructor with the Answer Key sheet. If self-scoring is wanted, produce a separate *instructor or self-check* HTML that is clearly labelled and never shared as the learner file.
- Radio input `value` attributes contain only the letter (A to D) and are identical in pattern for every question.

**Important Security Requirement**
Do not assume that visually hiding answers makes them inaccessible.
The learner-facing HTML files must completely exclude:
- Correct-answer indicators
- Answer keys
- Instructor-only metadata (learning objective, assessment focus, correct choice)
- Hidden answer fields
- Answer hashes, encoded answers, or scoring logic [v2 FIX]

The two Excel workbooks contain instructor answer keys, so treat them as instructor-facing resources. Store them, or label them, separately from learner materials when sharing. [v2 FIX] The same applies to the Wayground workbooks and `{COURSE_CODE}_Instructor_Answer_Key.html`. [v2.3 ANSWER-KEY]

### SECTION 6B: INSTRUCTOR ANSWER-KEY HTML  [v2.3 ANSWER-KEY]

**Objective.** Produce one standalone, printable HTML page, `{COURSE_CODE}_Instructor_Answer_Key.html`, that gives instructors both answer keys in a readable form. It is the HTML form of the Instructor Version above.

**Source.** Build it from the saved native workbooks: join the assessment sheet, the Answer Key sheet and the Assessment Blueprint sheet on the question number. Never retype questions or answers.

**Layout**
- A full-width **"INSTRUCTOR ONLY. Do not share with learners."** banner at the very top, in a strong warning colour, kept when printed
- A header with the title "Instructor Answer Key", the course title, the question counts, and the source workbook names
- A navigation bar with links to the Pre-Assessment and Post-Assessment sections
- Two sections, Pre-Assessment (20) and Post-Assessment (20), in that order. Each has:
  - A **quick answer grid**: one cell per question showing the question number and the correct letter, for fast marking
  - A summary line with the difficulty counts (Easy, Moderate, Challenging) and the correct-answer spread (A, B, C, D)
  - One card per question, showing:
    - the question number, module, topic and colour-coded difficulty tags, and an "Answer: X" badge;
    - the question text and all four choices as stored (letter, emoji, text), with the correct choice highlighted, in bold, and marked with a tick;
    - the learning objective and assessment focus from the Assessment Blueprint sheet;
    - the one-line explanation (Section 2A `explanation` field), if one exists, and, on Pre-Assessment cards, a link to the Documentation Reference. [v2.4 PREREQ]
- A closing note that the learner files contain no answers and should be scored with this page or the Answer Key sheets

**Design**
- Same palette and typography as the other HTML deliverables; inline CSS only, with no external assets, scripts or trackers
- Print-friendly CSS: hide the navigation bar, keep the banner, badge and highlight colours with `print-color-adjust: exact`, and avoid breaking a question card across pages
- Responsive layout (it works on a laptop and a tablet)
- HTML-escape every piece of text taken from the workbooks

**Classification.** Instructor-facing. Never link this page from the learner HTML files, and never put it in the same shared folder as the learner files unless it is clearly labelled.

### SECTION 7: ASSESSMENT QUALITY VALIDATION
Before finalizing Notebook 3, validate the following.

**Pre-Assessment Validation**
- Exactly 20 questions
- Exactly four choices per question
- Exactly one correct answer per question
- Correct difficulty distribution
- No missing answer choices
- No duplicated questions
- Accurate answer-key mapping
- The four choices of each question are distinct, and each starts with an emoji [v2 FIX]
- Correct-answer letter distribution meets the Section 1 target [v2 FIX]
- Every listed prerequisite is covered by at least two questions, and every question has a Documentation Reference URL that returns HTTP 200 when validated [v2.4 PREREQ]

**Post-Assessment Validation**
- Exactly 20 questions
- Exactly four choices per question
- Exactly one correct answer per question
- Correct difficulty distribution
- Appropriate module coverage (print the list of modules covered and not covered) [v2 FIX]
- No duplicated questions
- Accurate answer-key mapping
- No question text shared with the Pre-Assessment [v2 FIX]

**Excel Validation**
Read the saved files back from disk; do not validate the in-memory DataFrames. Confirm that: [v2 FIX]
- Two separate Excel files were generated
- Each workbook contains exactly three worksheets
- The worksheet names and their order are correct
- The column headers exactly match the specification
- The answer keys match their assessments, and each Correct Answer Text equals the chosen choice text
- The assessment blueprints reference valid question numbers, with difficulties that match
- No required field has a missing value
- Both files open independently
- Header rows are frozen, auto-filters are set, and headers are bold

**Wayground Validation [v2.1 WAYGROUND]**
Read each Wayground file back with a different reader from the one that wrote it (for example, Spark `read_files` with `headerRows => 0`). Confirm that:
- There is exactly one sheet, named `Create a Quiz`
- Row 1 exactly matches the 11 template headers, in order
- Row 2 exactly matches the template's guidance row
- The number of question rows is 20 (pre) and 20 (post)
- Every question and Options 1 to 4 match the native workbook exactly, and Option 5 is blank
- `Question Type` is `Multiple Choice` on every row
- `Correct Answer` is an integer from 1 to 4, and the option it points to equals the Answer Key's Correct Answer Text
- `Time in seconds` is set on every row, and `Answer explanation` is not empty
- The workspace copy is byte-identical to the built file
- An actual import into Wayground has **not** been tested unless you did it; report this as a manual check

**Instructor Answer-Key HTML Validation [v2.3 ANSWER-KEY]**
Re-read the saved workbooks and the saved HTML. Confirm that:
- The Pre section has exactly 20 question cards and the Post section exactly 20
- Each card has exactly one highlighted choice
- For every question, the "Answer: X" badge and the quick-grid letter equal the Answer Key's Correct Choice, and the highlighted choice text equals the Correct Answer Text
- The difficulty counts and answer spread shown on the page match the workbook
- The "INSTRUCTOR ONLY" banner is present
- No learner HTML file links to the answer-key page
- The workspace copy is byte-identical to the built file
- Report that the page has not been viewed in a browser, unless it was

**HTML Validation**
Confirm that:
- The Pre-Assessment HTML contains exactly 20 questions
- The Post-Assessment HTML contains exactly 20 questions
- Both files contain four choices per question (count the radio inputs: 80 in each)
- Every question and choice text from the dataset appears in the HTML [v2 FIX]
- Neither file exposes correct answers. Search the source for "Correct Choice", "Answer Key", "correct" and any answer-encoding attributes, and review every match in context. Matches in instruction text or question wording are acceptable; anything that reveals an answer is a failure. [v2 FIX]
- Both HTML files render correctly
- In the Summary HTML: every external link has `target="_blank"` and `rel="noopener noreferrer"`, every TOC anchor resolves, the glossary is sorted, and there is no lab-solution or checkpoint content [v2 FIX]

Add a Python validation cell that checks these structural requirements programmatically wherever possible.
Report validation failures clearly.
In the final report, separate checks that were **executed** from checks that need **manual or visual review**. [v2 FIX]

Save the notebook as: `{COURSE_CODE}_03_Course_Pre_Post_Assessments.ipynb`

---

# GLOBAL REQUIREMENTS FOR ALL THREE NOTEBOOKS

1. **SOURCE FIDELITY**: Treat the supplied lectures, demonstrations, labs and course documentation as the authoritative source. Do not invent missing content.
2. **COURSE COMPLETENESS**: Represent all modules appropriately. Do not leave out important lectures, demonstrations or labs.
3. **TECHNICAL ACCURACY**: Preserve exact terminology, commands, features and workflows.
4. **CONSISTENT STRUCTURE**: Use consistent module names, module numbering, technical terminology, heading hierarchy, table formatting and visual presentation.
5. **PROFESSIONAL NOTEBOOK DESIGN**: Each notebook includes a descriptive title, a brief purpose statement, a table of contents, numbered sections, Markdown explanations, well-formatted tables, executable Python cells where required, and clear output instructions.
6. **HTML EXPORT COMPATIBILITY**: Make sure Markdown headings render correctly, tables stay readable, links stay clickable, code cells are clearly separated, content is structured for HTML export, and instructor-only answers are excluded from learner-facing HTML files.
7. **GRADED LAB CONFIDENTIALITY**: For graded labs (see Section 2D), describe objectives and practised skills. Do not reveal solutions, reproduce hidden answer keys, or give complete implementation walkthroughs.
8. **CODE RELIABILITY**: All Python code must be complete, executable, clearly commented, compatible with the stated notebook environment, free of undefined variables, and designed to handle expected execution conditions. Include the necessary imports and dependencies, including `%pip install` lines for packages that are not preinstalled. [v2 FIX]
9. **VALIDATION**: Run structural and content checks before final delivery. Distinguish between checks that were actually executed and checks that need execution in the target environment.
10. **DELIVERABLE COMPLETENESS**: Do not provide only an outline or partial notebook content. Generate the complete notebooks with all required Markdown sections, tables, infographic prompts, assessment questions, answer keys, Python code cells, HTML export functionality, Excel export functionality, image rendering and validation routines.
11. **NOTEBOOK FORMAT IN DATABRICKS [v2 FIX]**: Create the notebooks as Python notebooks with Markdown cells. They may be exported as `.ipynb` (Jupyter format) for the deliverable filenames. Use `displayHTML` for previews in Databricks and `IPython.display.HTML` as the fallback.
12. **FILE PLACEMENT [v2 FIX]**: Put all deliverables in `STUDY_PACK_DIR`. After copying, confirm that each file exists and matches its source (same size and MD5 checksum).

---

# FINAL DELIVERABLE CHECKLIST

**Notebook 1**: `{COURSE_CODE}_01_Course_Infographic_Prompt.ipynb`
Must contain: course overview, module-wise visual summary, end-to-end workflow, key concepts, and the complete infographic generation prompt.

**Notebook 2**: `{COURSE_CODE}_02_Course_Summary_Glossary_Documentation.ipynb`
Must contain: course overview, module-wise summaries, lecture coverage, demonstration coverage, lab coverage, alphabetical glossary, official documentation references, HTML generation code, the one-page infographic generation prompt, infographic rendering code, and Notes and Gaps. [v2 FIX]

**Notebook 3**: `{COURSE_CODE}_03_Course_Pre_Post_Assessments.ipynb`
Must contain: 20 prerequisite-based Pre-Assessment MCQs, 20 Post-Assessment MCQs, instructor-facing questions with the correct answers highlighted, learner-facing questions without answers, structured assessment datasets, assessment blueprints, answer keys, the pre/post alignment table, Excel export code, Wayground export code [v2.1 WAYGROUND], HTML export code, and validation code.

**Excel Workbook 1**: `{COURSE_CODE}_Pre_Assessment.xlsx`
Must contain: Pre-Assessment (20 prerequisite MCQs), Answer Key (with explanations), Assessment Blueprint (with Documentation Reference).

**Excel Workbook 2**: `{COURSE_CODE}_Post_Assessment.xlsx`
Must contain: Post-Assessment (20 MCQs), Answer Key, Assessment Blueprint.

**HTML File 1**: `{COURSE_CODE}_Course_Summary_Reference.html`
Must contain: course overview, module summaries, glossary, official documentation links, Notes and Gaps, table of contents, professional styling.

**HTML File 2**: `{COURSE_CODE}_Pre_Assessment_Learner.html`
Must contain: 20 MCQs, four answer choices per question, no correct-answer indicators, no answer key, no scoring logic.

**HTML File 3**: `{COURSE_CODE}_Post_Assessment_Learner.html`
Must contain: 20 MCQs, four answer choices per question, no correct-answer indicators, no answer key, no scoring logic.

**Wayground Workbook 1 [v2.1 WAYGROUND]**: `{COURSE_CODE}_Wayground_Pre_Assessment.xlsx`
Must contain: one `Create a Quiz` sheet with the template headers, the guidance row, and 20 Multiple Choice questions with numeric correct answers, time limits and explanations.

**Wayground Workbook 2 [v2.1 WAYGROUND]**: `{COURSE_CODE}_Wayground_Post_Assessment.xlsx`
Must contain: the same layout, with 20 Multiple Choice questions.

**HTML File 4 [v2.3 ANSWER-KEY]**: `{COURSE_CODE}_Instructor_Answer_Key.html`
Must contain: the "INSTRUCTOR ONLY" banner, navigation, and Pre and Post sections, each with a quick answer grid, difficulty and answer-spread summary, and one card per question. Each card shows the highlighted correct choice, the learning objective and assessment focus, and the explanation if one exists. Print-friendly.

**Image File 1 [v2 FIX]**: `{COURSE_CODE}_Course_Summary_Infographic.png`
Must contain: an icon-first, low-text layout within the Notebook 1, Section 5A text budget. That means a course header with icon stats and an icon workflow; one card per module with an icon, a short title, a type and duration badge, and 3 icon chips; a Key Terms panel (8 to 12 terms, each with an icon); and a Learn More panel with QR codes, made only from verified URLs, and short topic labels. It must also be embedded at the top of the Summary HTML. [v2.2 ICON-FIRST]

---

# FINAL EXECUTION INSTRUCTIONS

Follow this sequence.

**Step 0: Confirm Scope and Environment [v2 FIX]**
Apply Section 0: the deliverable subset, run parameters, package installation, and the output locations.

**Step 1: Analyze Course Materials**
Review all supplied lectures, demonstrations, labs, exercises and documentation, reading every cell (Section 2B). Identify:
- Course title, and the `COURSE_CODE` derived from it (Section 0.4) [v2.4 COURSE-AGNOSTIC]
- Course prerequisites from `PREREQ_SOURCE`, with a verified documentation page for each (Notebook 3, Part A) [v2.4 PREREQ]
- Module structure
- Learning objectives
- Technical concepts
- Commands and features
- Demonstration workflows
- Laboratory activities
- Official documentation references
- Confidential lab and checkpoint content to exclude (Section 2D) [v2 FIX]

Then build and save `course_data.json` (Section 2A). [v2 FIX]

**Step 2: Generate Notebook 1**
Create the complete course infographic generation prompt.

**Step 3: Generate Notebook 2**
Create the module-wise summaries, glossary, documentation references (with URL verification), HTML export code, the one-page infographic generation prompt, and the infographic rendering code.

**Step 4: Generate Notebook 3**
Create the 20 prerequisite-based Pre-Assessment MCQs, 20 Post-Assessment MCQs, separate answer keys, separate assessment blueprints, the alignment table, Python export code and validation routines.

**Step 5: Generate Two Excel Workbooks**
Create `{COURSE_CODE}_Pre_Assessment.xlsx` and `{COURSE_CODE}_Post_Assessment.xlsx`, each with exactly three worksheets.

**Step 5A: Generate Two Wayground Import Workbooks [v2.1 WAYGROUND]**
Create `{COURSE_CODE}_Wayground_Pre_Assessment.xlsx` and `{COURSE_CODE}_Wayground_Post_Assessment.xlsx` following Notebook 3, Section 5A.

**Step 5B: Generate the Instructor Answer-Key HTML [v2.3 ANSWER-KEY]**
Create `{COURSE_CODE}_Instructor_Answer_Key.html` from the saved workbooks, following Notebook 3, Section 6B, and validate it (Section 7).

**Step 6: Generate Three HTML Files**
Create `{COURSE_CODE}_Course_Summary_Reference.html`, `{COURSE_CODE}_Pre_Assessment_Learner.html` and `{COURSE_CODE}_Post_Assessment_Learner.html`. (The fourth HTML file, `{COURSE_CODE}_Instructor_Answer_Key.html`, is created in Step 5B.) [v2.3 ANSWER-KEY]

**Step 6A: Generate the Infographic Image [v2 FIX]**
Create `{COURSE_CODE}_Course_Summary_Infographic.png` with an image-generation tool if one is available. Otherwise render it programmatically (Section 6A) and state that limitation. Either way, follow the icon-first text budget (Notebook 1, Section 5A) and embed the image at the top of the Summary HTML (Section 6A, step 7). [v2.2 ICON-FIRST]

**Step 7: Perform Quality Checks**
Verify:
- Course coverage
- Technical accuracy
- Assessment question counts
- Answer-key correctness
- Workbook independence
- HTML rendering
- Documentation hyperlinks
- QR codes and infographic layout [v2 FIX]
- Python execution
- File completeness

**Step 8: Deliver All Files**
- Provide all twelve files, or the requested subset, as downloadable deliverables in `STUDY_PACK_DIR`.
- Confirm each file's presence and integrity (size and checksum) after copying. [v2 FIX]
- Do not stop after generating only the notebook content.
- Where the execution environment permits, generate, execute, validate and save the actual files.
- If any required capability is unavailable, clearly identify the limitation rather than claiming completion.

**Step 9: Final Report [v2 FIX]**
Report:
- The chosen `COURSE_CODE`, and the files delivered, with their paths
- Earlier deliverables left in place (other prefix or no prefix) [v2.4 COURSE-AGNOSTIC]
- The files skipped, and why
- The validation checks executed, and their results
- The checks that need manual review
- The Gaps Report summary

---

# FINAL QUALITY EXPECTATION
The output must be complete, technically accurate, professionally formatted, instructor-ready, learner-friendly, and suitable for corporate technical training.

Prioritize:
- Source fidelity
- Technical accuracy
- Comprehensive course coverage
- Professional presentation
- Practical usability
- Reliable code execution
- Assessment quality
- Independent Excel workbooks
- HTML export compatibility
- Learner-file answer security [v2 FIX]
- Deliverable completeness

---

# NON-NEGOTIABLE FINAL REQUIREMENT
Unless a subset is requested (Section 0.1), generate exactly:
- 3 Jupyter notebooks
- 2 separate Excel workbooks
- 3 HTML files
- 1 infographic PNG [v2 FIX]
- 2 Wayground quiz-import workbooks [v2.1 WAYGROUND]
- 1 instructor answer-key HTML [v2.3 ANSWER-KEY]

**TOTAL: 12 DELIVERABLE FILES**

The Pre-Assessment workbook must contain 20 prerequisite MCQs, and the Post-Assessment workbook must contain 20 MCQs. Every filename starts with `{COURSE_CODE}_`. [v2.4]
Each workbook must have its own answer key and assessment blueprint.
The Wayground files must match the Wayground template exactly and contain the same questions and answers as the native workbooks. [v2.1 WAYGROUND]
Never merge the two assessment workbooks.
Do not fabricate course content, documentation links or execution results.
Deliver the completed files only after running all validation checks the execution environment supports.

---

## Appendix A: Revision Log (v1.0 → v2.4)

| # | Gap found in v1.0 | Fix in v2.0 | Section |
|---|---|---|---|
| 1 | No rule for producing only some deliverables, or for choosing between notebooks and final files | Scope selection; default to actual files | 0.1 |
| 2 | No output location defined | `STUDY_PACK_DIR` and `STAGING_VOLUME` parameters; checksum check after copying | 0.2, 3, G12 |
| 3 | `openpyxl` and `qrcode` not installed on serverless compute | `%pip install` required | 0.3, G8 |
| 4 | Writing `.xlsx` straight to UC Volumes fails (no random-access seeks); a failed path can stay blocked | Build in local temp storage, then copy with a single whole-file write to a fresh path | 0.3, NB3 S5 |
| 5 | In-memory data lost on session restart | Single source of truth saved as `course_data.json` | 2A |
| 6 | "Module" undefined (agenda item vs notebook vs section) | Module definition rule; read every cell | 2B |
| 7 | No standard way to report missing information | Gaps Report, included in Notebook 2 and the HTML | 2C |
| 8 | Graded labs not identifiable from the materials; demo checkpoints contain answers | Treat all labs, and all checkpoint or answer cells, as confidential | 2D |
| 9 | Infographic image not a listed deliverable; no fallback when image generation is unavailable | PNG added as deliverable 9; programmatic rendering and its validation | 3, 6A |
| 10 | Key Terms word limit ambiguous | Definitions only; target 8 words or fewer in total | NB2 S6 §5 |
| 11 | Several cloud doc variants; duplicate URLs in the course | Cloud variants column; keep duplicates as supplied and flag them | NB2 S4 |
| 12 | URL verification method undefined | HTTP GET with status code and date recorded | NB2 S4 |
| 13 | Self-reading notebook Markdown cells is not straightforward in Databricks | Workspace export API method, with a dataset fallback | NB2 S5 |
| 14 | "Label A./B." conflicted with "emoji first" in Excel cells | Storage and display rule | NB3 S1 |
| 15 | Answer-distribution target vague | Explicit per-letter targets | NB3 S1 |
| 16 | "Under 60 seconds" not measurable | Word-count guideline | NB3 S1 |
| 17 | "Every major module" undefined for Post-Assessment coverage | Definition, plus a covered/not-covered report | NB3 S3 |
| 18 | No check for pre/post question overlap | Overlap forbidden and validated; alignment table | NB3 S4, S7 |
| 19 | openpyxl cannot auto-fit row heights | Estimated row heights | NB3 S5 |
| 20 | Learner HTML auto-scoring would embed answers | No client-side scoring; printable answer sheet | NB3 S6 |
| 21 | Validation could run on in-memory data rather than the saved files | Validate by reading the files back | NB3 S7 |
| 22 | Plain keyword search for leaked answers gives false positives | Review each match in context | NB3 S7 |
| 23 | No final report format | Step 9 Final Report | Execution |
| 24 | No format for importing the quizzes into Wayground | Two Wayground import workbooks with a fixed column mapping, explanations and their own validation (v2.1) | 3, 2A, NB3 S5A, S7 |
| 25 | Infographic repeated the summary text and was too dense | Icon-first design, hard text budget, icon mapping, vector icon library, budget and icon checks, and embedding at the top of the Summary HTML (v2.2) | NB1 S2, S5, S5A; NB2 S6 items 2-7; NB2 S6A; Step 6A |
| 26 | Instructor Version existed only inside the notebook, with no shareable answer-key file | Standalone `{COURSE_CODE}_Instructor_Answer_Key.html` with a quick answer grid, highlighted answers and blueprint metadata, plus its own validation (v2.3) | 3, NB3 S6, S6B, S7; Step 5B |
| 27 | Prompt tied to one course (fixed filenames, course-specific examples); Pre-Assessment drew on course content and had only 10 questions | `COURSE_TITLE`, `COURSE_CODE`, `PREREQ_SOURCE` and `DOCS_BASE_URL` parameters; `{COURSE_CODE}_` filename prefix; generic examples; 20 prerequisite questions (12/6/2), each grounded in a verified documentation page, with explanation and Documentation Reference columns (v2.4) | 0.2, 0.4, 2A, 2B, 3; NB1 S5A; NB3 S1, Part A, S4, S5, S5A, S6B, S7; Steps 1, 9 |

> **Note:** v1.0 contained no Databricks App section. Every section that v1.0 did contain is kept in v2.0, including those not executed in the last run (Notebooks 1 to 3, HTML generation from notebook cells, and the instructor-facing displays).
