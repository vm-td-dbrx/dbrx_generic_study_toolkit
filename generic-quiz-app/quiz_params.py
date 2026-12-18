"""Prompt 3 run parameters: build, load, check (generic template v2.2; do not edit).

Usage in a Databricks notebook:
    import sys; sys.path.append("<REPO_ROOT>/generic-quiz-app")
    import quiz_params as qp
    p = qp.build_parameters("<REPO_ROOT>/generic-quiz-app/quiz_parameters.template.json",
                            COURSE_CODE="GENAI_DMAD", COURSE_TITLE="...", STUDY_PACK_DIR="/Workspace/.../Study Pack/",
                            QUIZ_CATALOG="...", WAREHOUSE_ID="...", HOST_EMAILS="a@b.com", REPO_ROOT="/Workspace/.../dbrx_generic_study_toolkit")
    # writes <INPUT_DIR>/<COURSE_CODE>_quiz_parameters.json and returns the filled parameters
    print(qp.check_inputs(p))        # validates both workbooks with load_questions.read_bank
    text = qp.render(open(".../app.yaml.template").read(), p)   # replaces every {{TOKEN}}
"""
import io
import json
import os
import re
import sys
from datetime import date

REQUIRED = ("COURSE_CODE", "COURSE_TITLE", "STUDY_PACK_DIR", "QUIZ_CATALOG", "WAREHOUSE_ID", "HOST_EMAILS")


def _dir(path):
    return path if path.endswith("/") else path + "/"


def _write(path, text):
    """Write a text file; fall back to the workspace API when a plain open() is refused."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        from databricks.sdk import WorkspaceClient
        from databricks.sdk.service.workspace import ImportFormat
        WorkspaceClient().workspace.upload(path, io.BytesIO(text.encode()), format=ImportFormat.AUTO, overwrite=True)


def _emails(value):
    items = value if isinstance(value, (list, tuple)) else str(value or "").split(",")
    return [e.strip().lower() for e in items if e and e.strip()]


def params_path(p):
    return p["INPUT_DIR"] + p["COURSE_CODE"] + "_quiz_parameters.json"


def build_parameters(template_path, **given):
    """Fill the template with the given values and defaults, validate, write the file, return the parameters."""
    with open(template_path, encoding="utf-8") as f:
        t = json.load(f)
    p = dict(t["parameters"])
    unknown = [k for k in given if k not in p]
    if unknown:
        raise KeyError(f"Unknown parameters: {unknown}")
    p.update({k: v for k, v in given.items() if v not in (None, "")})
    missing = [k for k in t["_required"] if not p.get(k)]
    if missing:
        raise ValueError(f"Missing required parameters: {missing}")
    code = p["COURSE_CODE"]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from load_questions import CODE_PATTERN
    if not re.fullmatch(CODE_PATTERN, code):
        raise ValueError("COURSE_CODE must be 2 to 24 uppercase letters, digits or underscores, e.g. GENAI_DMAD")
    p["STUDY_PACK_DIR"] = _dir(p["STUDY_PACK_DIR"])
    p["INPUT_DIR"] = _dir(p["INPUT_DIR"] or f'{p["STUDY_PACK_DIR"]}{code}_course_files/')
    p["PRE_WORKBOOK"] = p["PRE_WORKBOOK"] or f"{code}_Pre_Assessment.xlsx"
    p["POST_WORKBOOK"] = p["POST_WORKBOOK"] or f"{code}_Post_Assessment.xlsx"
    p["APP_NAME"] = p["APP_NAME"] or f'{code.lower().replace("_", "-")}-quiz'
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,28}[a-z0-9]", p["APP_NAME"]):
        raise ValueError("APP_NAME must be 3 to 30 lowercase letters, digits or hyphens")
    p["APP_DIR"] = _dir(p["APP_DIR"] or f'{p["STUDY_PACK_DIR"]}{code}_quiz_app/')
    p["DASHBOARD_NAME"] = p["DASHBOARD_NAME"] or f"{code} Quiz Results"
    p["HOST_EMAILS"] = _emails(p["HOST_EMAILS"])
    if not p["HOST_EMAILS"] or not all("@" in e for e in p["HOST_EMAILS"]):
        raise ValueError("HOST_EMAILS needs at least one valid email")
    p["TIMER_OPTIONS"] = [int(x) for x in (p["TIMER_OPTIONS"] if isinstance(p["TIMER_OPTIONS"], list) else str(p["TIMER_OPTIONS"]).split(","))]
    p["DEFAULT_TIMER"], p["QUESTIONS_PER_BANK"] = int(p["DEFAULT_TIMER"]), int(p["QUESTIONS_PER_BANK"])
    if p["DEFAULT_TIMER"] not in p["TIMER_OPTIONS"]:
        raise ValueError("DEFAULT_TIMER must be one of TIMER_OPTIONS")
    if p["QUESTIONS_PER_BANK"] < 1:
        raise ValueError("QUESTIONS_PER_BANK must be at least 1")
    if not re.fullmatch(r"[A-Za-z0-9_]+", p["QUIZ_CATALOG"] + p["QUIZ_SCHEMA"]):
        raise ValueError("QUIZ_CATALOG and QUIZ_SCHEMA may hold only letters, digits and underscores")
    out = {"_about": t["_about"], "_required": t["_required"], "parameters": p, "parameter_help": t["parameter_help"], "outputs": t["outputs"]}
    _write(params_path(p), json.dumps(out, indent=2, ensure_ascii=False))
    return p


def load_parameters(path):
    """Return (parameters, outputs) from a filled file."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d["parameters"], d["outputs"]


def tokens(p):
    return {"COURSE_TITLE": p["COURSE_TITLE"], "COURSE_CODE": p["COURSE_CODE"], "QUIZ_CATALOG": p["QUIZ_CATALOG"],
            "QUIZ_SCHEMA": p["QUIZ_SCHEMA"], "HOST_EMAILS": ",".join(p["HOST_EMAILS"]), "TIMER_OPTIONS": ",".join(map(str, p["TIMER_OPTIONS"])),
            "DEFAULT_TIMER": str(p["DEFAULT_TIMER"]), "QUESTIONS_PER_BANK": str(p["QUESTIONS_PER_BANK"]),
            "APP_NAME": p["APP_NAME"], "WAREHOUSE_ID": p["WAREHOUSE_ID"]}


def render(text, p, json_escape=False):
    """Replace every {{TOKEN}}; fail if any is left. Use json_escape=True for the dashboard template."""
    for k, v in tokens(p).items():
        text = text.replace("{{" + k + "}}", json.dumps(v)[1:-1] if json_escape else v)
    if "{{" in text:
        raise ValueError("Unreplaced tokens: " + ", ".join(sorted(set(re.findall(r"\{\{\w+\}\}", text)))))
    return text


def check_inputs(p):
    """Both workbooks exist and pass the loader's checks; returns the question counts."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from load_questions import read_bank
    counts = {}
    for kind, name in (("pre", p["PRE_WORKBOOK"]), ("post", p["POST_WORKBOOK"])):
        path = p["INPUT_DIR"] + name
        if not os.path.exists(path):
            raise FileNotFoundError(f"{path} not found; run Prompt 2 first")
        counts[kind] = len(read_bank(path))
    return counts


def save_outputs(p, **values):
    """Record results (app URL, dashboard id, counts, notes ...) in the parameters file."""
    path = params_path(p)
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    d["outputs"].update(values)
    d["outputs"]["run_date"] = str(date.today())
    _write(path, json.dumps(d, indent=2, ensure_ascii=False))
    return d["outputs"]
