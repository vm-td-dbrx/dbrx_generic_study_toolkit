"""Live course quiz, generic template v2 (do not edit; every course value comes from app.yaml).

Questions come from the Unity Catalog table QUESTIONS_TABLE (rows for COURSE_CODE with assessment
'pre' or 'post'). Sessions, participant attempts and answers are written to the Unity Catalog tables
SESSIONS_TABLE, ATTEMPTS_TABLE and RESPONSES_TABLE through the SQL warehouse DATABRICKS_WAREHOUSE_ID.
Before opening a session the host picks the assessment, the number of questions and the timer.
"""
import html
import logging
import os
import queue
import random
import re
import threading
import time
import uuid
from datetime import datetime, timezone

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementParameterListItem, StatementState
from flask import Flask, Response, jsonify, request

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("quiz")
app = Flask(__name__)
w = WorkspaceClient()


def env(name, default=""):
    return (os.environ.get(name) or default).strip()


def env_int(name, default):
    try:
        return int(env(name, str(default)))
    except ValueError:
        return default


# --------------------------------------------------------------------------- Configuration (app.yaml)
COURSE_TITLE = env("COURSE_TITLE", "Course Quiz")
COURSE_CODE = env("COURSE_CODE")
WAREHOUSE_ID = env("DATABRICKS_WAREHOUSE_ID")
TABLES = {"questions": env("QUESTIONS_TABLE"), "sessions": env("SESSIONS_TABLE"),
          "attempts": env("ATTEMPTS_TABLE"), "responses": env("RESPONSES_TABLE")}
HOSTS = {e.strip().lower() for e in env("HOST_EMAILS").split(",") if e.strip()}
TIMERS = sorted({int(t) for t in re.split(r"[,\s]+", env("TIMER_OPTIONS", "30,45,60")) if t.isdigit() and int(t) > 0}) or [30, 45, 60]
DEFAULT_TIMER = env_int("DEFAULT_TIMER", 45)
DEFAULT_TIMER = DEFAULT_TIMER if DEFAULT_TIMER in TIMERS else TIMERS[len(TIMERS) // 2]
DEFAULT_QUESTIONS = max(1, env_int("DEFAULT_QUESTIONS", 20))
KIND_LABEL = {"pre": "Pre-Assessment", "post": "Post-Assessment"}
DIFF_ORDER = ["Easy", "Medium", "Hard"]
lock = threading.RLock()


# --------------------------------------------------------------------------- Unity Catalog access (SQL warehouse)
def qname(full):
    parts = full.split(".")
    if len(parts) != 3 or any(not p or "`" in p for p in parts):
        raise ValueError(f"table name must be catalog.schema.table, got {full!r}")
    return ".".join(f"`{p}`" for p in parts)


def run_sql(statement, params=None):
    """Run one statement with named parameters {name: (value, type)} and return the rows as dicts."""
    if not WAREHOUSE_ID:
        raise RuntimeError("DATABRICKS_WAREHOUSE_ID is not set (add the sql-warehouse app resource)")
    items = []
    for name, (value, typ) in (params or {}).items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        items.append(StatementParameterListItem(name=name, value=None if value is None else str(value), type=typ))
    r = w.statement_execution.execute_statement(warehouse_id=WAREHOUSE_ID, statement=statement,
                                                parameters=items or None, wait_timeout="50s")
    deadline = time.time() + 300
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING) and time.time() < deadline:
        time.sleep(1)
        r = w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        msg = r.status.error.message if r.status.error else ""
        raise RuntimeError(f"{r.status.state.value}: {msg}"[:300])
    schema = r.manifest.schema if r.manifest else None
    cols = [c.name for c in schema.columns] if schema and schema.columns else []
    rows = list(r.result.data_array or []) if r.result else []
    chunk = r.result.next_chunk_index if r.result else None
    while chunk is not None:
        part = w.statement_execution.get_statement_result_chunk_n(r.statement_id, chunk)
        rows += part.data_array or []
        chunk = part.next_chunk_index
    return [dict(zip(cols, row)) for row in rows]


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]  # UTC


COLUMNS = {
    "sessions": [("session_id", "STRING"), ("course_code", "STRING"), ("assessment", "STRING"), ("host_email", "STRING"),
                 ("num_questions", "INT"), ("timer_seconds", "INT"), ("started_at", "TIMESTAMP"), ("ended_at", "TIMESTAMP")],
    "attempts": [("attempt_id", "STRING"), ("session_id", "STRING"), ("course_code", "STRING"), ("assessment", "STRING"),
                 ("participant_name", "STRING"), ("joined_at", "TIMESTAMP"), ("finished_at", "TIMESTAMP"),
                 ("num_questions", "INT"), ("answered_count", "INT"), ("correct_count", "INT"), ("score", "INT")],
    "responses": [("response_id", "STRING"), ("session_id", "STRING"), ("attempt_id", "STRING"), ("participant_name", "STRING"), ("course_code", "STRING"),
                  ("assessment", "STRING"), ("question_no", "INT"), ("question_text", "STRING"), ("difficulty", "STRING"),
                  ("selected_option", "INT"), ("correct_option", "INT"), ("is_correct", "BOOLEAN"), ("response_ms", "INT"),
                  ("points", "INT"), ("answered_at", "TIMESTAMP")],
}
BATCH = 10  # rows per INSERT statement
WQ = queue.Queue()  # writes run in order on one background thread, so the quiz never waits for the warehouse
DB = {"ok": None, "error": None}


def db_status():
    return {"ok": DB["ok"], "error": DB["error"], "pending": WQ.qsize()}


def _insert(table, rows):
    cols = COLUMNS[table]
    params, values = {}, []
    for i, row in enumerate(rows):
        marks = []
        for col, typ in cols:
            name = f"r{i}_{col}"
            if typ == "TIMESTAMP":
                params[name] = (row.get(col), "STRING")
                marks.append(f"CAST(:{name} AS TIMESTAMP)")
            else:
                params[name] = (row.get(col), typ)
                marks.append(f":{name}")
        values.append("(" + ", ".join(marks) + ")")
    run_sql(f"INSERT INTO {qname(TABLES[table])} ({', '.join(c for c, _ in cols)}) VALUES {', '.join(values)}", params)


def _execute(job):
    err = None
    for attempt in range(3):
        try:
            if job[0] == "insert":
                for i in range(0, len(job[2]), BATCH):
                    _insert(job[1], job[2][i:i + BATCH])
            else:
                run_sql(job[1], job[2])
            DB.update(ok=True, error=None)
            return
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:300]}"
            time.sleep(2 * (attempt + 1))
    DB.update(ok=False, error=err)
    log.error("Write failed after 3 tries (the data is in this line): %s | %r", err, job)


def writer():
    while True:
        job = WQ.get()
        held = None
        if job[0] == "insert":
            time.sleep(1)  # collect the other answers to the same question, then write them together
            rows = list(job[2])
            while True:
                try:
                    nxt = WQ.get_nowait()
                except queue.Empty:
                    break
                if nxt[0] == "insert" and nxt[1] == job[1]:
                    rows += nxt[2]
                else:
                    held = nxt  # keep the order: write this batch first, then the held job
                    break
            job = ("insert", job[1], rows)
        _execute(job)
        if held:
            _execute(held)


# --------------------------------------------------------------------------- Question bank
def norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


CACHE = {}


def load_bank(kind, refresh=False):
    """Questions for COURSE_CODE and kind from the question table, cached until the host reloads."""
    with lock:
        if not refresh and kind in CACHE:
            return CACHE[kind]
    try:
        rows = run_sql(
            f"SELECT question_no, question_text, option_1, option_2, option_3, option_4, correct_option, difficulty, explanation"
            f" FROM {qname(TABLES['questions'])} WHERE course_code = :course AND assessment = :kind ORDER BY question_no",
            {"course": (COURSE_CODE, "STRING"), "kind": (kind, "STRING")})
    except Exception as e:
        return {"questions": [], "skipped": 0, "error": f"Cannot read the question table: {type(e).__name__}: {str(e)[:250]}"}
    questions, seen, skipped = [], set(), 0
    for r in rows:
        options = [str(r.get(f"option_{i}") or "").strip() for i in range(1, 5)]
        try:
            answer = int(r.get("correct_option"))
        except (TypeError, ValueError):
            answer = 0
        key = norm(r.get("question_text"))
        if not key or key in seen or not all(options) or not 1 <= answer <= 4:
            skipped += 1
            continue
        seen.add(key)
        d = str(r.get("difficulty") or "").strip().title()
        questions.append({"text": str(r["question_text"]).strip(), "options": options, "answer": answer,
                          "explanation": str(r.get("explanation") or "").strip(),
                          "difficulty": d if d in DIFF_ORDER else "Medium"})
    result = {"questions": questions, "skipped": skipped, "error": None}
    with lock:
        CACHE[kind] = result
    return result


def stratified(pool, n):
    """Pick n questions keeping the pool's difficulty proportions, ordered Easy -> Hard."""
    groups = {d: [q for q in pool if q["difficulty"] == d] for d in DIFF_ORDER}
    n = max(1, min(n, len(pool)))
    exact = {d: n * len(g) / len(pool) for d, g in groups.items()}
    quota = {d: int(v) for d, v in exact.items()}
    for d in sorted(DIFF_ORDER, key=lambda d: exact[d] - quota[d], reverse=True):
        if sum(quota.values()) < n and quota[d] < len(groups[d]):
            quota[d] += 1
    picked = []
    for d in DIFF_ORDER:
        picked += random.sample(groups[d], min(quota[d], len(groups[d])))
    return picked


# --------------------------------------------------------------------------- Live session state (one app instance)
S = {"id": None, "status": "idle", "kind": None, "questions": [], "idx": -1, "timer": DEFAULT_TIMER,
     "q_started": 0.0, "players": {}, "answers": {}}


def user_email():
    return (request.headers.get("X-Forwarded-Email") or request.headers.get("X-Forwarded-Preferred-Username") or "").lower()


def is_host():
    # fail closed: with no HOST_EMAILS configured nobody can open /host or call the host API
    return bool(HOSTS) and user_email() in HOSTS


def remaining():
    return max(0, S["timer"] - (time.time() - S["q_started"]))


def tick():
    if S["status"] == "question" and remaining() <= 0:
        S["status"] = "reveal"


def leaderboard(limit=10):
    rows = sorted(S["players"].items(), key=lambda kv: (-kv[1]["score"], kv[1]["joined"]))
    return [{"rank": i + 1, "name": p["name"], "score": p["score"], "correct": p["correct"]}
            for i, (_, p) in enumerate(rows[:limit])]


def finish():
    """End the session and write one attempt row per participant."""
    if S["status"] in ("idle", "finished"):
        return
    S["status"] = "finished"
    ended = now_iso()
    WQ.put(("sql", f"UPDATE {qname(TABLES['sessions'])} SET ended_at = CAST(:ended AS TIMESTAMP) WHERE session_id = :sid",
            {"ended": (ended, "STRING"), "sid": (S["id"], "STRING")}))
    rows = [{"attempt_id": pid, "session_id": S["id"], "course_code": COURSE_CODE, "assessment": S["kind"],
             "participant_name": p["name"], "joined_at": p["joined_at"], "finished_at": ended,
             "num_questions": len(S["questions"]), "answered_count": p["answered"], "correct_count": p["correct"],
             "score": p["score"]} for pid, p in S["players"].items()]
    if rows:
        WQ.put(("insert", "attempts", rows))


def forbidden():
    return jsonify(error="Only the host can do this"), 403


# --------------------------------------------------------------------------- API
@app.get("/api/health")
def health():
    return jsonify(ok=True, db=db_status(), course_code=COURSE_CODE, tables=TABLES, warehouse_set=bool(WAREHOUSE_ID),
                   timers=TIMERS, default_timer=DEFAULT_TIMER, default_questions=DEFAULT_QUESTIONS)


@app.get("/api/host/bank")
def host_bank():
    if not is_host():
        return forbidden()
    kind = request.args.get("kind", "pre")
    kind = kind if kind in KIND_LABEL else "pre"
    b = load_bank(kind, refresh=request.args.get("refresh") == "1")
    qs = b["questions"]
    return jsonify(count=len(qs), mix={d: sum(q["difficulty"] == d for q in qs) for d in DIFF_ORDER},
                   skipped=b["skipped"], error=b["error"], table=TABLES["questions"], course_code=COURSE_CODE, db=db_status())


@app.post("/api/host/start")
def host_start():
    if not is_host():
        return forbidden()
    body = request.get_json(force=True, silent=True) or {}
    kind = body.get("kind") if body.get("kind") in KIND_LABEL else "pre"
    pool = load_bank(kind)["questions"]
    if not pool:
        return jsonify(error="No questions for this assessment in the question table"), 400
    try:
        timer = int(body.get("timer", DEFAULT_TIMER))
    except (TypeError, ValueError):
        timer = DEFAULT_TIMER
    timer = timer if timer in TIMERS else DEFAULT_TIMER
    try:
        n = int(body.get("n", DEFAULT_QUESTIONS))
    except (TypeError, ValueError):
        n = DEFAULT_QUESTIONS
    with lock:
        if S["status"] in ("lobby", "question", "reveal"):
            return jsonify(error="A session is already open. End it before opening a new one."), 409
        questions = stratified(pool, n)
        S.update(id=uuid.uuid4().hex[:12], status="lobby", kind=kind, questions=questions, idx=-1,
                 timer=timer, q_started=0.0, players={}, answers={})
        sid = S["id"]
    WQ.put(("insert", "sessions", [{"session_id": sid, "course_code": COURSE_CODE, "assessment": kind,
                                    "host_email": user_email(), "num_questions": len(questions),
                                    "timer_seconds": timer, "started_at": now_iso(), "ended_at": None}]))
    return jsonify(ok=True, session_id=sid, questions=len(questions), timer=timer)


@app.post("/api/host/next")
def host_next():
    if not is_host():
        return forbidden()
    with lock:
        tick()
        if S["status"] in ("lobby", "reveal"):
            if S["idx"] + 1 >= len(S["questions"]):
                finish()
            else:
                S["idx"] += 1
                S["status"], S["q_started"] = "question", time.time()
                S["answers"][S["idx"]] = {}
                q = S["questions"][S["idx"]]
                # the dashboard's Live page reads the question on screen from the sessions row
                WQ.put(("sql", f"UPDATE {qname(TABLES['sessions'])} SET current_question_no = :no, current_question_text = :text,"
                        " current_option_1 = :o1, current_option_2 = :o2, current_option_3 = :o3, current_option_4 = :o4,"
                        " current_correct_option = :ans, current_question_at = CAST(:at AS TIMESTAMP) WHERE session_id = :sid",
                        {"no": (S["idx"] + 1, "INT"), "text": (q["text"], "STRING"), "o1": (q["options"][0], "STRING"),
                         "o2": (q["options"][1], "STRING"), "o3": (q["options"][2], "STRING"), "o4": (q["options"][3], "STRING"),
                         "ans": (q["answer"], "INT"), "at": (now_iso(), "STRING"), "sid": (S["id"], "STRING")}))
    return jsonify(ok=True, status=S["status"], idx=S["idx"])


@app.post("/api/host/reveal")
def host_reveal():
    if not is_host():
        return forbidden()
    with lock:
        if S["status"] == "question":
            S["status"] = "reveal"
    return jsonify(ok=True)


@app.post("/api/host/end")
def host_end():
    if not is_host():
        return forbidden()
    with lock:
        finish()
    return jsonify(ok=True)


@app.post("/api/join")
def join():
    name = re.sub(r"\s+", " ", str((request.get_json(force=True, silent=True) or {}).get("name", ""))).strip()[:40]
    with lock:
        if S["status"] in ("idle", "finished"):
            return jsonify(error="No quiz is open right now. Wait for the host to start one."), 409
        if not name:
            return jsonify(error="Enter your name"), 400
        if any(p["name"].lower() == name.lower() for p in S["players"].values()):
            return jsonify(error="That name is taken; add an initial"), 409
        pid = uuid.uuid4().hex[:16]
        S["players"][pid] = {"name": name, "score": 0, "correct": 0, "answered": 0,
                             "joined": time.time(), "joined_at": now_iso()}
        sid = S["id"]
    return jsonify(pid=pid, session_id=sid)


@app.post("/api/answer")
def answer():
    body = request.get_json(force=True, silent=True) or {}
    pid = body.get("pid")
    try:
        choice = int(body.get("option", 0))
    except (TypeError, ValueError):
        choice = 0
    with lock:
        tick()
        if pid not in S["players"] or S["status"] != "question":
            return jsonify(error="Answers are closed"), 409
        idx = S["idx"]
        q = S["questions"][idx]
        if not 1 <= choice <= len(q["options"]):
            return jsonify(error="Invalid option"), 400
        if pid in S["answers"][idx]:
            return jsonify(error="Already answered"), 409
        elapsed = time.time() - S["q_started"]
        correct = choice == q["answer"]
        points = round(500 + 500 * max(0.0, 1 - elapsed / S["timer"])) if correct else 0
        S["answers"][idx][pid] = (choice, points)
        p = S["players"][pid]
        p["score"] += points
        p["correct"] += int(correct)
        p["answered"] += 1
        row = {"response_id": uuid.uuid4().hex, "session_id": S["id"], "attempt_id": pid, "participant_name": p["name"], "course_code": COURSE_CODE,
               "assessment": S["kind"], "question_no": idx + 1, "question_text": q["text"], "difficulty": q["difficulty"],
               "selected_option": choice, "correct_option": q["answer"], "is_correct": correct,
               "response_ms": int(elapsed * 1000), "points": points, "answered_at": now_iso()}
    WQ.put(("insert", "responses", [row]))
    return jsonify(ok=True)


@app.get("/api/state")
def state():
    pid = request.args.get("pid")
    host = request.args.get("host") == "1" and is_host()
    with lock:
        tick()
        out = {"status": S["status"], "session_id": S["id"], "assessment": KIND_LABEL.get(S["kind"]),
               "idx": S["idx"], "total": len(S["questions"]), "timer": S["timer"],
               "players": len(S["players"]), "leaderboard": leaderboard(), "db_ok": DB["ok"] is not False}
        if S["status"] in ("question", "reveal") and S["idx"] >= 0:
            q = S["questions"][S["idx"]]
            answers = S["answers"].get(S["idx"], {})
            out.update(question=q["text"], options=q["options"], difficulty=q["difficulty"],
                       remaining=round(remaining(), 1) if S["status"] == "question" else 0, answered=len(answers))
            if S["status"] == "reveal":
                out.update(correct=q["answer"], explanation=q["explanation"],
                           distribution=[sum(1 for c, _ in answers.values() if c == i + 1) for i in range(len(q["options"]))])
            if pid in answers:
                out["your_choice"], out["your_points"] = answers[pid]
        if pid in S["players"]:
            p = S["players"][pid]
            ranks = [r["name"] for r in leaderboard(limit=10**6)]
            out["me"] = {"name": p["name"], "score": p["score"], "correct": p["correct"], "rank": ranks.index(p["name"]) + 1}
        if host:
            out["db"] = db_status()
    return jsonify(out)


# --------------------------------------------------------------------------- Pages
BASE_CSS = """
*{box-sizing:border-box} body{margin:0;font-family:'Segoe UI',Helvetica,Arial,sans-serif;color:#1B3139;background:#F9F7F4}
header{background:#1B3139;color:#fff;padding:16px 24px;border-bottom:6px solid #FF3621;display:flex;justify-content:space-between;align-items:center;gap:12px}
header h1{margin:0;font-size:22px} header small{color:#DCE6EA} main{max-width:1000px;margin:0 auto;padding:18px}
.card{background:#fff;border:1px solid #E2E0DA;border-radius:12px;padding:16px 20px;margin:12px 0}
button{font-size:15px;padding:9px 16px;border-radius:8px;border:1px solid #1B5162;background:#1B5162;color:#fff;cursor:pointer;margin:4px 4px 4px 0}
button.alt{background:#fff;color:#1B5162} button:disabled{opacity:.45;cursor:default} select,input[type=text]{font-size:15px;padding:8px 10px;border:1px solid #C9D3D6;border-radius:8px}
.opt{display:block;width:100%;text-align:left;background:#fff;color:#1B3139;border:2px solid #C9D3D6;padding:14px;font-size:17px;margin:8px 0}
.opt.sel{border-color:#2272B4;background:#EEF5FB} .opt.ok{border-color:#00A972;background:#E3F6EE} .opt.bad{border-color:#FF3621;background:#FFF1EC}
.timer{font-size:34px;font-weight:700;color:#FF3621} .muted{color:#5A6F77;font-size:14px} .q{font-size:22px;font-weight:600;margin:6px 0 12px}
table{border-collapse:collapse;width:100%} td,th{padding:6px 8px;border-bottom:1px solid #E2E0DA;text-align:left} .warn{color:#B3261E}
.url{font-family:Consolas,monospace;font-size:18px;background:#F4F8FB;padding:8px 12px;border-radius:8px;word-break:break-all}
"""
SOUND_JS = """
let AC=null;function ac(){if(!AC)AC=new (window.AudioContext||window.webkitAudioContext)();return AC}
function tone(f,d,t){if(muted)return;try{const c=ac(),o=c.createOscillator(),g=c.createGain();o.type=t||'sine';o.frequency.value=f;g.gain.setValueAtTime(.18,c.currentTime);g.gain.exponentialRampToValueAtTime(.001,c.currentTime+d);o.connect(g);g.connect(c.destination);o.start();o.stop(c.currentTime+d)}catch(e){}}
function chime(){tone(660,.18);setTimeout(()=>tone(880,.25),160)} function tickSnd(){tone(1000,.06,'square')}
function setMute(m){muted=m;localStorage.setItem(MUTE_KEY,m?'1':'0');const b=document.getElementById('mute');if(b)b.textContent=m?'Sound off (M)':'Sound on (M)';if(!m)ac()}
document.addEventListener('keydown',e=>{if((e.key==='m'||e.key==='M')&&e.target.tagName!=='INPUT')setMute(!muted)});
"""
ESC = "function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]))}"

PLAY_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ – Quiz</title><style>__CSS__</style></head><body>
<header><div><h1>__TITLE__</h1><small>Live quiz</small></div><button id="mute" class="alt" onclick="setMute(!muted)">Sound off (M)</button></header>
<main><div id="view" class="card">Loading…</div></main>
<script>
const MUTE_KEY='quiz_mute_participant';let muted=localStorage.getItem(MUTE_KEY)!=='0';
__SOUND__ __ESC__
let pid=sessionStorage.getItem('quiz_pid'),sid=sessionStorage.getItem('quiz_sid'),last='',lastSec=null;
async function api(u,b){const r=await fetch(u,b?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}:{});const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
async function joinQuiz(){const n=document.getElementById('name').value;try{const j=await api('api/join',{name:n});pid=j.pid;sid=j.session_id;sessionStorage.setItem('quiz_pid',pid);sessionStorage.setItem('quiz_sid',sid);last='';poll()}catch(e){document.getElementById('err').textContent=e.message}}
async function pick(i){try{await api('api/answer',{pid:pid,option:i});tone(520,.08);last='';poll()}catch(e){}}
function render(s){const v=document.getElementById('view');
 if(pid&&s.session_id!==sid){pid=null;sessionStorage.removeItem('quiz_pid')}
 if(!pid){if(s.status==='idle'||s.status==='finished'){v.innerHTML='<p>No quiz is open yet. This page updates automatically when the host starts one.</p>';return}
  if(last!=='join'){v.innerHTML='<h2>Join the '+esc(s.assessment)+'</h2><p><input type="text" id="name" maxlength="40" placeholder="Your name" onkeydown="if(event.key===\\'Enter\\')joinQuiz()"> <button onclick="joinQuiz()">Join</button></p><p id="err" class="warn"></p>';last='join'}return}
 const me=s.me||{};const head='<p class="muted">'+esc(me.name)+' · score '+(me.score||0)+(me.rank?' · rank '+me.rank+' of '+s.players:'')+'</p>';
 if(s.status==='lobby'){v.innerHTML=head+'<h2>You are in!</h2><p>Waiting for the host to start ('+s.players+' joined).</p>';last='lobby';return}
 if(s.status==='finished'){v.innerHTML=head+'<h2>Quiz complete</h2><p>Final score <b>'+(me.score||0)+'</b>, '+(me.correct||0)+' of '+s.total+' correct, rank '+(me.rank||'-')+' of '+s.players+'.</p>';if(last!=='fin'){chime();last='fin'}return}
 const key=s.status+s.idx+(s.your_choice||'');const secs=Math.ceil(s.remaining||0);
 if(s.status==='question'&&lastSec!==secs){if(secs<=5&&secs>0)tickSnd();lastSec=secs}
 if(key===last&&s.status==='question'){document.getElementById('t').textContent=secs+'s';return}
 let h=head+'<div style="display:flex;justify-content:space-between"><span class="muted">Question '+(s.idx+1)+' of '+s.total+' · '+esc(s.difficulty)+'</span><span class="timer" id="t">'+(s.status==='question'?secs+'s':'')+'</span></div><div class="q">'+esc(s.question)+'</div>';
 s.options.forEach((o,i)=>{let c='opt';if(s.your_choice===i+1)c+=' sel';if(s.status==='reveal'){if(s.correct===i+1)c+=' ok';else if(s.your_choice===i+1)c+=' bad'}
  h+='<button class="'+c+'" '+((s.status!=='question'||s.your_choice)?'disabled':'')+' onclick="pick('+(i+1)+')">'+esc(o)+'</button>'});
 if(s.status==='reveal'){h+='<p><b>'+(s.your_choice===s.correct?'Correct! +'+s.your_points:(s.your_choice?'Not quite.':'Time is up.'))+'</b> '+esc(s.explanation)+'</p>';if(last.indexOf('reveal')!==0)chime()}
 else if(s.your_choice){h+='<p class="muted">Answer locked in. Waiting for the reveal…</p>'}
 v.innerHTML=h;last=(s.status==='reveal'?'reveal':'')+key}
async function poll(){try{render(await api('api/state'+(pid?'?pid='+pid:'')))}catch(e){}}
setMute(muted);poll();setInterval(poll,1000);
</script></body></html>"""

HOST_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ – Host</title><style>__CSS__</style></head><body>
<header><div><h1>__TITLE__</h1><small>Host controls</small></div><button id="mute" class="alt" onclick="setMute(!muted)">Sound on (M)</button></header>
<main>
<div class="card"><b>Participant URL</b> (share this link):<div class="url" id="purl"></div></div>
<div class="card" id="setup"><h2>Set up a session</h2>
<p>Assessment: <select id="kind" onchange="loadBank(false)"><option value="pre">Pre-Assessment</option><option value="post">Post-Assessment</option></select>
<button class="alt" onclick="loadBank(true)">Reload questions</button></p>
<p id="bank" class="muted">Loading questions…</p>
<p>Questions: <select id="n"></select> &nbsp; Timer: <select id="timer">__TIMERS__</select> seconds per question</p>
<p><button id="startBtn" onclick="startSession()" disabled>Open session</button></p><p id="db" class="muted"></p></div>
<div class="card" id="live"></div>
</main><script>
const MUTE_KEY='quiz_mute_host';let muted=localStorage.getItem(MUTE_KEY)==='1';
__SOUND__ __ESC__
const DEFAULT_N=__DEFAULT_N__;
document.getElementById('purl').textContent=location.href.replace(/host\\/?(\\?.*)?$/,'');
async function api(u,b){const r=await fetch(u,b?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}:{});const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
function kind(){return document.getElementById('kind').value}
async function loadBank(refresh){const b=document.getElementById('bank');b.textContent='Loading questions…';document.getElementById('startBtn').disabled=true;
 try{const j=await api('api/host/bank?kind='+kind()+(refresh?'&refresh=1':''));
  b.innerHTML=j.error?'<span class="warn">'+esc(j.error)+'</span>':'<b>'+j.count+'</b> questions for '+esc(j.course_code)+' in '+esc(j.table)+' (Easy '+j.mix.Easy+', Medium '+j.mix.Medium+', Hard '+j.mix.Hard+')'+(j.skipped?' · '+j.skipped+' invalid rows skipped':'');
  let h='';for(let i=1;i<=j.count;i++)h+='<option'+(i===Math.min(DEFAULT_N,j.count)?' selected':'')+'>'+i+'</option>';document.getElementById('n').innerHTML=h;
  document.getElementById('startBtn').disabled=!j.count;
  document.getElementById('db').innerHTML=j.db.ok===false?'<span class="warn">Last write to Unity Catalog failed: '+esc(j.db.error)+'</span>':'Results are saved to Unity Catalog.'}
 catch(e){b.innerHTML='<span class="warn">'+esc(e.message)+'</span>'}}
async function startSession(){try{await api('api/host/start',{kind:kind(),n:+document.getElementById('n').value,timer:+document.getElementById('timer').value});ac();poll()}catch(e){alert(e.message)}}
async function act(a){try{await api('api/host/'+a,{});poll()}catch(e){alert(e.message)}}
let lastKey='',lastSec=null;
function board(s){return '<h3>Leaderboard</h3><table><tr><th>#</th><th>Name</th><th>Score</th><th>Correct</th></tr>'+s.leaderboard.map(r=>'<tr><td>'+r.rank+'</td><td>'+esc(r.name)+'</td><td>'+r.score+'</td><td>'+r.correct+'</td></tr>').join('')+'</table>'}
function render(s){const v=document.getElementById('live');document.getElementById('setup').style.display=(s.status==='idle'||s.status==='finished')?'':'none';
 if(s.status==='idle'){v.innerHTML='<p class="muted">No session open.</p>';return}
 const key=s.status+s.idx;const secs=Math.ceil(s.remaining||0);
 if(s.status==='question'&&lastSec!==secs){if(secs<=5&&secs>0)tickSnd();lastSec=secs}
 if(key!==lastKey&&(s.status==='reveal'||s.status==='finished'))chime();lastKey=key;
 let h='<h2>'+esc(s.assessment)+' · session '+esc(s.session_id)+'</h2><p class="muted">'+s.players+' participants · '+s.total+' questions · '+s.timer+' s per question'+(s.db_ok?'':' · <span class="warn">results not being saved</span>')+'</p>';
 if(s.status==='lobby')h+='<p>Waiting for participants to join…</p><button onclick="act(\\'next\\')">Start question 1</button> <button class="alt" onclick="act(\\'end\\')">End session</button>';
 if(s.status==='question'||s.status==='reveal'){h+='<div style="display:flex;justify-content:space-between"><span class="muted">Question '+(s.idx+1)+' of '+s.total+' · '+esc(s.difficulty)+' · '+s.answered+'/'+s.players+' answered</span><span class="timer">'+(s.status==='question'?secs+'s':'')+'</span></div><div class="q">'+esc(s.question)+'</div>';
  s.options.forEach((o,i)=>{h+='<div class="opt'+(s.status==='reveal'&&s.correct===i+1?' ok':'')+'">'+esc(o)+(s.distribution?' – <b>'+s.distribution[i]+'</b>':'')+'</div>'});
  if(s.status==='reveal')h+='<p>'+esc(s.explanation)+'</p>';
  h+=(s.status==='question'?'<button onclick="act(\\'reveal\\')">Reveal answer</button> ':'<button onclick="act(\\'next\\')">'+(s.idx+1<s.total?'Next question':'Show final results')+'</button> ')+'<button class="alt" onclick="act(\\'end\\')">End session</button>'}
 if(s.status==='finished')h+='<p><b>Session complete.</b> Results are in the attempts and responses tables.</p>';
 v.innerHTML=h+board(s)}
async function poll(){try{render(await api('api/state?host=1'))}catch(e){}}
setMute(muted);loadBank(false);poll();setInterval(poll,1000);
</script></body></html>"""


def page(template):
    timers = "".join(f'<option{" selected" if t == DEFAULT_TIMER else ""}>{t}</option>' for t in TIMERS)
    body = (template.replace("__CSS__", BASE_CSS).replace("__SOUND__", SOUND_JS).replace("__ESC__", ESC)
            .replace("__TIMERS__", timers).replace("__DEFAULT_N__", str(DEFAULT_QUESTIONS))
            .replace("__TITLE__", html.escape(COURSE_TITLE)))
    return Response(body, mimetype="text/html")


@app.get("/")
def play():
    return page(PLAY_HTML)


@app.get("/host")
def host():
    if not is_host():
        return Response("<h2>Host access only</h2><p>Open the participant page instead: <a href='./'>Join the quiz</a></p>", status=403, mimetype="text/html")
    return page(HOST_HTML)


threading.Thread(target=writer, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("DATABRICKS_APP_PORT", "8000")))
