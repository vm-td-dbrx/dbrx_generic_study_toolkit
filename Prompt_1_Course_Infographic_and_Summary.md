# PROMPT 1: Course Infographic and Summary Page

Produces two files for one course: an icon-first infographic (PNG) and a standalone summary HTML page with that infographic at the top. This prompt is independent. It reads the course materials itself and needs nothing from Prompts 2, 3 or 4.

> Study pack prompts: **1** infographic and summary (this file) | **2** Pre and Post question workbooks | **3** quiz schema, questions and app folder | **4** cleanup.

---

## 0. RUN PARAMETERS

Fill these in, or detect them from the course materials.

| Parameter | Description | Default / example |
|---|---|---|
| `COURSE_TITLE` | Full course title, read from the agenda or first notebook | `<Course Title>` |
| `COURSE_CODE` | File prefix `<TRACK>_<SHORT>`: the learning track plus a short code (initials of the significant words in the title, or the official code), uppercase letters and digits only in each part, at most 24 characters in all. Tracks: `GENAI` (generative AI), `DE` (data engineering), `DA` (data analyst), `ML` (machine learning), `SP` (Spark); other tracks can be added with a short uppercase token | `GENAI_DMAD` |
| `COURSE_ROOT` | Workspace folder with the course notebooks | `/Workspace/Users/<user>/<course>/` |
| `PREREQ_SOURCE` | Where the prerequisites are listed (agenda notebook or course overview) | `<COURSE_ROOT>/AGENDA` |
| `DOCS_BASE_URL` | Official documentation site | `https://docs.databricks.com/aws/en/` |
| `STUDY_PACK_DIR` | Parent folder for everything generated for the course | `<COURSE_ROOT>/Study Pack/` |
| `COURSE_FILES_DIR` | Folder for the course material files | `<STUDY_PACK_DIR>/<COURSE_CODE>_course_files/` |
| `LOCAL_TMP` | Local scratch folder | `/tmp/course_out/` |

---

## 1. DELIVERABLES

| # | Output | File |
|---|---|---|
| 1 | Icon-first course infographic | `{COURSE_CODE}_Course_Infographic.png` (and `.svg` if rendered as vector) |
| 2 | Course summary HTML page with the infographic at the top | `{COURSE_CODE}_Course_Summary.html` |

Working file (not a deliverable): `course_data.json` in `LOCAL_TMP`, the single source of truth for both outputs.

---

## 2. GLOBAL RULES

1. **Source fidelity.** Use only the course materials. Do not invent modules, concepts, commands, features, URLs or answers. If something is missing, say so in the Notes and Gaps section of the HTML page.
2. **Read everything.** A module is one agenda entry, usually one numbered notebook (lecture, demo or lab). Keep the course's own numbering and order. Read every cell of every module. Skip the agenda notebook and `Includes/` helpers except for metadata (duration, prerequisites, requirements). Notebooks hold much HTML, SVG and CSS: export the source, strip the markup and read the remaining text and code. Say in Notes and Gaps that interactive diagrams were not viewed.
3. **Lab confidentiality.** Unless the course says otherwise, treat every lab, and any cell labelled Checkpoint, Answer or Solution, as confidential. Describe what is practised, never solution values or code.
4. **One dataset.** Build `course_data.json` first and generate both outputs from it. Never retype content by hand. It holds:
   * `course`: title, code, subtitle, objective, audience (or `null`), prerequisites, learning outcomes, requirements, total duration and duration without optional modules, workflow stages (6 to 8)
   * `modules[]`: number, title, type (Lecture, Demo or Lab), minutes, optional flag, objective, 3 to 5 concepts, tools and commands, takeaways, source notebook path
   * `glossary[]`: term, definition, module numbers (about 2 to 3 terms per module)
   * `docs[]`: topic, title, URL, modules, verification status and date
5. **Files.** Run `%pip install qrcode pillow matplotlib` only if a library is missing. Build each file in `LOCAL_TMP`, then copy it to `COURSE_FILES_DIR` in one whole-file write (create the folders first). After copying, read the file back and confirm size and MD5 match.
6. **URLs.** Keep URLs exactly as the course gives them. When internet access is available, check each with an HTTP GET (follow redirects, 10-second timeout) and record the status and date. A URL that cannot be checked is `unverified` and is listed in Notes and Gaps. Take the page title from the page's own heading, not from memory.
7. **Honesty.** Never claim a check, an image generation or a deployment that did not happen. Separate checks you ran from checks that need a person to look.
8. **Prefix.** Every file starts with `{COURSE_CODE}_`. Nothing is written inside the course notebooks folder except `STUDY_PACK_DIR`.

---

## 3. DELIVERABLE 1: ICON-FIRST INFOGRAPHIC

**Goal.** One portrait page (about 8:11, at least 2400 px wide) that summarises the whole course mostly through icons and graphics. The HTML page carries the full text, so the image is a visual digest, not a second copy. There are no QR codes: links live in the HTML page.

**Layout, top to bottom**
1. **Header:** course title, subtitle, and icon stats (modules, lectures, demos, labs, total minutes).
2. **Course journey:** 6 to 8 icon stages joined by arrows, each with a label of no more than 2 words. Base it on the course's own learning journey when one exists.
3. **Module cards:** one per module, in course order. Each card has a number badge, a short title (no more than 4 words), a type-and-duration badge coloured by module type (mark optional modules), one large module icon, and exactly 3 concept chips (an icon plus no more than 3 words each).
4. **Key terms:** 8 to 12 terms, each with an icon and a definition of no more than 6 words.
5. **Legend:** module-type colours (Lecture, Demo, Lab).

**Text budget:** about 350 visible words or fewer on the whole image. No sentences, objectives or takeaways on module cards.

**Icon rules**
* One flat, consistent icon style, drawn as vector shapes with `matplotlib.patches`, in the module-type colour.
* Generic symbols only: layers, code brackets, database, magnifier, table grid, puzzle piece, clock, chart, gauge, rocket, people, key, shield, flask, flag, nodes. No vendor logos, mascots, screenshots or emoji glyphs.
* Each icon must match its concept. Labs show what is practised ("Define", "Query", "Visualize"), never answers.

**Rendering**
* If an image-generation tool is available, write a self-contained prompt from `course_data.json` that follows the layout above and save it in the HTML page's appendix. Otherwise say so and render with Python: `matplotlib` for layout (figure 8 x 11 in at 300 dpi, a 800 x 1100 unit axis with y inverted), icons from patches, PNG output, SVG too when practical.

**Checks (run them and report the results)**
* Every module has a card, in the right order, with the right number and type.
* The word limits above hold (assert them in code), and the total word count is reported.
* Text fits inside its panel with no overlap (measure with `matplotlib.textpath.TextPath`; one axis unit is 0.72 pt on the 8 in wide figure) and nothing is cut off at the bottom.
* If you cannot view the image yourself, ask the user to look at it once.

---

## 4. DELIVERABLE 2: COURSE SUMMARY HTML PAGE

**Goal.** One standalone, responsive, printable page that holds the full course summary, with the infographic at the top.

**Sections, in order**
1. **Header:** course title and subtitle.
2. **Course infographic:** the PNG embedded once as a base64 data URI so the page works on its own, with an "Open full-size image" link to the file next to the page. Re-embed it whenever the image is regenerated.
3. **Course overview:** objective, audience (or "Not stated in course materials"), prerequisites, learning outcomes, requirements, and a module table (number, title, type, duration, optional marked).
4. **Module summaries:** for each module: objective; key concepts; tools and commands; for demos the purpose, main steps and outcome; for labs the skills practised only (Rule 3); and 3 to 5 takeaways. Write "Not applicable" for a subsection that does not fit the module type.
5. **Glossary:** alphabetical table of term, definition and module(s).
6. **Documentation links:** grouped by topic, each a clickable hyperlink with title, related modules and verification status. Hyperlinks only, no QR codes.
7. **Notes and gaps:** missing information, modules summarised only partly, unverified URLs, and capabilities that were unavailable (for example, no image-generation tool, no SVG, diagrams not viewed).

**Design**
* Clickable table of contents (sticky on desktop), modules colour-coded by type, consistent headings, styled tables.
* Inline CSS only; no external scripts, fonts or trackers.
* External links open in a new tab with `rel="noopener noreferrer"`.
* Print CSS hides the navigation and keeps the colours.
* Image alt text, readable contrast, HTML-escaped text.

**Checks:** every TOC anchor resolves; every module appears; the glossary is sorted; the embedded image decodes to the same bytes as the image file; no lab solution or checkpoint content appears (search the page for the lab's solution identifiers and values); every link in the page is either verified or marked unverified.

---

## 5. EXECUTION ORDER

1. Confirm the scope and fill in the run parameters.
2. Read the course and build `course_data.json`.
3. Render and check the infographic.
4. Build and check the HTML page with the infographic embedded.
5. Copy both files to `COURSE_FILES_DIR` and confirm size and MD5.

## 6. FINAL REPORT

Report: the `COURSE_CODE` chosen; each output with its path; checks run with results; checks that need a person (viewing the image, reading the page once); the Notes and Gaps summary; and any capability that was not available.
