"""Load a Wayground-format question workbook into the quiz_questions table (generic template v2; do not edit).

Usage in a Databricks notebook:
    import sys; sys.path.append("<REPO_ROOT>/generic-quiz-app")
    from load_questions import load_bank
    load_bank(spark, "/tmp/course_out/GENAI_DMAD_Pre_Assessment.xlsx",
              "<catalog>.quiz_app.quiz_questions", "GENAI_DMAD", "pre")

Only the rows for that course_code and assessment are replaced, so courses and the
pre/post banks never overwrite each other. Returns the number of rows now in the table
for that course_code and assessment.
"""
import os
import re
from datetime import datetime, timezone

import openpyxl

HEADERS = ["Question Text", "Question Type", "Option 1", "Option 2", "Option 3", "Option 4", "Option 5",
           "Correct Answer", "Time in seconds", "Image Link", "Answer explanation"]
DIFFICULTIES = ("Easy", "Medium", "Hard")
CODE_PATTERN = r"[A-Z0-9][A-Z0-9_]{1,23}"  # <TRACK>_<SHORT>, e.g. GENAI_DMAD; no quotes, safe in the SQL filter below
COLUMNS = ["course_code", "assessment", "question_no", "module", "topic", "difficulty", "question_text",
           "option_1", "option_2", "option_3", "option_4", "correct_option", "explanation", "doc_url",
           "time_seconds", "source_file", "loaded_at"]


def _norm(text):
    return re.sub(r"\s+", " ", str(text if text is not None else "")).strip()


def _key(text):
    return _norm(text).lower()


def read_bank(path):
    """Return the question records in a Wayground workbook, or raise ValueError naming the problem."""
    wb = openpyxl.load_workbook(path, data_only=True)
    if "Create a Quiz" not in wb.sheetnames:
        raise ValueError(f"{path}: sheet 'Create a Quiz' not found")
    ws = wb["Create a Quiz"]
    header = [_norm(c.value) for c in ws[1]][:len(HEADERS)]
    if [h.lower() for h in header] != [h.lower() for h in HEADERS]:
        raise ValueError(f"{path}: row 1 headers {header} do not match the Wayground template {HEADERS}")

    extra = {}  # question text -> details from the Answer Key sheet
    if "Answer Key" in wb.sheetnames:
        ak = wb["Answer Key"]
        hdr = [_key(c.value) for c in ak[1]]
        col = {name: hdr.index(name) for name in ("question text", "difficulty", "module", "topic",
                                                  "documentation reference") if name in hdr}
        if "question text" in col:
            for r in ak.iter_rows(min_row=2, values_only=True):
                if r[col["question text"]]:
                    extra[_key(r[col["question text"]])] = {
                        k: (_norm(r[i]) or None) for k, i in col.items() if k != "question text"}

    rows, problems = [], []
    for n, r in enumerate(ws.iter_rows(min_row=3, max_col=len(HEADERS), values_only=True), start=3):
        r = list(r) + [None] * (len(HEADERS) - len(r))
        text = _norm(r[0])
        if not text:
            continue
        options = [_norm(o) for o in r[2:6]]
        try:
            answer = int(float(r[7]))
        except (TypeError, ValueError):
            answer = None
        if _key(r[1] or "Multiple Choice") != "multiple choice":
            problems.append(f"row {n}: Question Type must be Multiple Choice")
        elif not all(options) or len(set(map(str.lower, options))) != 4:
            problems.append(f"row {n}: Option 1 to Option 4 must be four different, non-empty choices")
        elif _norm(r[6]):
            problems.append(f"row {n}: Option 5 must be blank")
        elif answer not in (1, 2, 3, 4):
            problems.append(f"row {n}: Correct Answer must be a number from 1 to 4")
        else:
            x = extra.get(text.lower(), {})
            difficulty = (x.get("difficulty") or "Medium").title()
            try:
                seconds = int(float(r[8])) if r[8] not in (None, "") else None
            except (TypeError, ValueError):
                seconds = None
            rows.append({"question_no": len(rows) + 1, "module": x.get("module"), "topic": x.get("topic"),
                         "difficulty": difficulty if difficulty in DIFFICULTIES else "Medium",
                         "question_text": text, "option_1": options[0], "option_2": options[1],
                         "option_3": options[2], "option_4": options[3], "correct_option": answer,
                         "explanation": _norm(r[10]) or None, "doc_url": x.get("documentation reference"),
                         "time_seconds": seconds})
    if problems:
        raise ValueError(f"{path}: " + "; ".join(problems))
    if not rows:
        raise ValueError(f"{path}: no question rows found from row 3 down")
    if len({_key(q['question_text']) for q in rows}) != len(rows):
        raise ValueError(f"{path}: duplicate question text")
    return rows


def load_bank(spark, path, table, course_code, assessment):
    """Replace the (course_code, assessment) rows of `table` with the questions in the workbook at `path`."""
    if assessment not in ("pre", "post"):
        raise ValueError("assessment must be 'pre' or 'post'")
    if not re.fullmatch(CODE_PATTERN, course_code or ""):
        raise ValueError("course_code must be 2 to 24 uppercase letters, digits or underscores, e.g. GENAI_DMAD")
    from pyspark.sql import types as T

    schema = T.StructType([
        T.StructField("course_code", T.StringType(), False), T.StructField("assessment", T.StringType(), False),
        T.StructField("question_no", T.IntegerType(), False), T.StructField("module", T.StringType()),
        T.StructField("topic", T.StringType()), T.StructField("difficulty", T.StringType()),
        T.StructField("question_text", T.StringType(), False),
        *[T.StructField(f"option_{i}", T.StringType(), False) for i in range(1, 5)],
        T.StructField("correct_option", T.IntegerType(), False), T.StructField("explanation", T.StringType()),
        T.StructField("doc_url", T.StringType()), T.StructField("time_seconds", T.IntegerType()),
        T.StructField("source_file", T.StringType()), T.StructField("loaded_at", T.TimestampType())])
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    data = [{**q, "course_code": course_code, "assessment": assessment,
             "source_file": os.path.basename(path), "loaded_at": now} for q in read_bank(path)]
    df = spark.createDataFrame([tuple(d[c] for c in COLUMNS) for d in data], schema)
    where = f"course_code = '{course_code}' AND assessment = '{assessment}'"  # both values validated above
    df.write.mode("overwrite").option("replaceWhere", where).saveAsTable(table)
    return spark.table(table).where(where).count()
