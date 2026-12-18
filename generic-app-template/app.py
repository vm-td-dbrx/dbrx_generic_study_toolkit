"""Live course quiz for Databricks Academy courses.

Reads every .xlsx/.xlsm at the top level of the Pre/Post question-bank folders (Wayground template,
sheet 'Create a Quiz', difficulty from the 'Answer Key' sheet), runs a host-paced live quiz, and stores
sessions, attempts and responses in Lakebase (schema `quiz`).
"""
import base64
import html
import io
import logging
import os
import random
import re
import threading
import time
import uuid

import openpyxl
import psycopg
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.workspace import ExportFormat, ObjectType
from flask import Flask, Response, jsonify, request

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("quiz")
app = Flask(__name__)
w = WorkspaceClient()

COURSE_TITLE = os.environ.get("COURSE_TITLE", "Course Quiz")
FOLDERS = {"pre": os.environ.get("PRE_BANK_FOLDER", ""), "post": os.environ.get("POST_BANK_FOLDER", "")}
KIND_LABEL = {"pre": "Pre-Assessment", "post": "Post-Assessment"}
HOSTS = {e.strip().lower() for e in os.environ.get("HOST_EMAILS", "").split(",") if e.strip()}
TIMERS = [15, 20, 30, 45, 60]
DIFF_ORDER = ["Easy", "Medium", "Hard"]
lock = threading.RLock()

# --------------------------------------------------------------------------- Lakebase
_token = {"value": None, "expires": 0.0}
DB = {"ok": False, "error": "not initialised"}
DDL = [
    "CREATE SCHEMA IF NOT EXISTS quiz",
    """CREATE TABLE IF NOT EXISTS quiz.quiz_sessions (
        session_id TEXT PRIMARY KEY, assessment TEXT NOT NULL, course_title TEXT, host_email TEXT,
        num_questions INT, timer_seconds INT, source_files TEXT,
        started_at TIMESTAMPTZ DEFAULT now(), ended_at TIMESTAMPTZ)""",
    """CREATE TABLE IF NOT EXISTS quiz.quiz_attempts (
        attempt_id TEXT PRIMARY KEY, session_id TEXT REFERENCES quiz.quiz_sessions(session_id),
        participant_name TEXT NOT NULL, joined_at TIMESTAMPTZ DEFAULT now(),
        score INT DEFAULT 0, correct_count INT DEFAULT 0, answered_count INT DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS quiz.quiz_responses (
        response_id BIGSERIAL PRIMARY KEY, session_id TEXT, attempt_id TEXT, question_number INT,
        question_text TEXT, difficulty TEXT, selected_option INT, correct_option INT, is_correct BOOLEAN,
        response_ms INT, points INT, answered_at TIMESTAMPTZ DEFAULT now())""",
]


def _password():
    if not _token["value"] or time.time() > _token["expires"]:
        cred = w.postgres.generate_database_credential(endpoint=os.environ["LAKEBASE_ENDPOINT"])
        _token.update(value=cred.token, expires=time.time() + 45 * 60)  # tokens last ~1 hour
    return _token["value"]


def _connect():
    return psycopg.connect(
        host=os.environ["PGHOST"], dbname=os.environ.get("PGDATABASE", "databricks_postgres"),
        user=os.environ["PGUSER"], port=int(os.environ.get("PGPORT", "5432")),
        password=_password(), sslmode=os.environ.get("PGSSLMODE", "require"), connect_timeout=15)


def init_db():
    try:
        with _connect() as conn:
            for stmt in DDL:
                conn.execute(stmt)
        DB.update(ok=True, error=None)
        log.info("Lakebase schema quiz is ready")
    except Exception as e:  # the quiz still runs; results are not stored
        DB.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
        log.error("Lakebase init failed: %s", DB["error"])


def db_write(sql, params):
    def run():
        try:
            with _connect() as conn:
                conn.execute(sql, params)
            if not DB["ok"]:
                DB.update(ok=True, error=None)
        except Exception as e:
            DB.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
            log.error("Lakebase write failed: %s", DB["error"])
    threading.Thread(target=run, daemon=True).start()


# --------------------------------------------------------------------------- Question banks
def norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def parse_bank(path):
    raw = base64.b64decode(w.workspace.export(path, format=ExportFormat.AUTO).content)
    wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
    if "Create a Quiz" not in wb.sheetnames:
        raise ValueError("sheet 'Create a Quiz' not found")
    difficulty = {}
    if "Answer Key" in wb.sheetnames:
        ak = wb["Answer Key"]
        header = [norm(c.value) for c in ak[1]]
        if "question text" in header and "difficulty" in header:
            qi, di = header.index("question text"), header.index("difficulty")
            for row in ak.iter_rows(min_row=2, values_only=True):
                if row[qi]:
                    d = str(row[di] or "").strip().title()
                    difficulty[norm(row[qi])] = d if d in DIFF_ORDER else "Medium"
    questions = []
    for row in wb["Create a Quiz"].iter_rows(min_row=3, max_col=11, values_only=True):
        row = list(row) + [None] * (11 - len(row))
        text = str(row[0] or "").strip()
        if not text:
            continue
        if str(row[1] or "Multiple Choice").strip().lower() != "multiple choice":
            continue
        options = [str(o).strip() for o in row[2:7]]
        options = [o for o in options if o and o != "None"]
        try:
            answer = int(float(row[7]))
        except (TypeError, ValueError):
            continue
        if len(options) < 2 or not 1 <= answer <= len(options):
            continue
        questions.append({"text": text, "options": options, "answer": answer,
                          "explanation": str(row[10] or "").strip(),
                          "difficulty": difficulty.get(norm(text), "Medium")})
    return questions


def scan_folder(kind):
    folder = FOLDERS.get(kind, "")
    files, skipped = [], []
    try:
        objects = list(w.workspace.list(folder))
    except Exception as e:
        return files, [{"file": folder, "reason": f"cannot read folder ({type(e).__name__}); grant the app CAN_READ"}]
    for o in sorted(objects, key=lambda x: x.path):
        name = o.path.rsplit("/", 1)[-1]
        if o.object_type == ObjectType.DIRECTORY:
            skipped.append({"file": name + "/", "reason": "subfolder (only top-level files are read)"})
        elif name.startswith("~$"):
            skipped.append({"file": name, "reason": "temporary lock file"})
        elif not name.lower().endswith((".xlsx", ".xlsm")):
            skipped.append({"file": name, "reason": "not an .xlsx/.xlsm file"})
        else:
            try:
                qs = parse_bank(o.path)
                if qs:
                    files.append({"file": name, "questions": qs, "count": len(qs)})
                else:
                    skipped.append({"file": name, "reason": "no valid Multiple Choice rows"})
            except Exception as e:
                skipped.append({"file": name, "reason": f"could not be read: {str(e)[:120]}"})
    return files, skipped


CACHE = {}


def bank(kind, refresh=False):
    with lock:
        if refresh or kind not in CACHE:
            CACHE[kind] = scan_folder(kind)
        return CACHE[kind]


def build_pool(kind, selected):
    files, _ = bank(kind)
    pool, seen = [], set()
    for f in files:
        if f["file"] in selected:
            for q in f["questions"]:
                if norm(q["text"]) not in seen:  # de-duplicate across files
                    seen.add(norm(q["text"]))
                    pool.append(q)
    return pool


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


# --------------------------------------------------------------------------- Live session state
S = {"id": None, "status": "idle", "kind": None, "questions": [], "idx": -1, "timer": 30,
     "q_started": 0.0, "players": {}, "answers": {}}


def user_email():
    return (request.headers.get("X-Forwarded-Email") or request.headers.get("X-Forwarded-Preferred-Username") or "").lower()


def is_host():
    return not HOSTS or user_email() in HOSTS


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
    S["status"] = "finished"
    db_write("UPDATE quiz.quiz_sessions SET ended_at = now() WHERE session_id = %s", (S["id"],))


# --------------------------------------------------------------------------- API
@app.get("/api/health")
def health():
    return jsonify(ok=True, db=DB)


@app.get("/api/host/files")
def host_files():
    if not is_host():
        return jsonify(error="Only the host can do this"), 403
    kind = request.args.get("kind", "pre")
    files, skipped = bank(kind, refresh=request.args.get("refresh") == "1")
    return jsonify(files=[{"file": f["file"], "count": f["count"],
                           "mix": {d: sum(q["difficulty"] == d for q in f["questions"]) for d in DIFF_ORDER}} for f in files],
                   skipped=skipped, db=DB)


@app.post("/api/host/pool")
def host_pool():
    if not is_host():
        return jsonify(error="Only the host can do this"), 403
    body = request.get_json(force=True)
    return jsonify(size=len(build_pool(body.get("kind", "pre"), set(body.get("files", [])))))


@app.post("/api/host/start")
def host_start():
    if not is_host():
        return jsonify(error="Only the host can do this"), 403
    body = request.get_json(force=True)
    kind = body.get("kind", "pre")
    selected = set(body.get("files", []))
    pool = build_pool(kind, selected)
    if not pool:
        return jsonify(error="No questions in the selected files"), 400
    timer = int(body.get("timer", 30))
    timer = timer if timer in TIMERS else 30
    questions = stratified(pool, int(body.get("n", 20)))
    with lock:
        S.update(id=uuid.uuid4().hex[:12], status="lobby", kind=kind, questions=questions, idx=-1,
                 timer=timer, q_started=0.0, players={}, answers={})
    db_write("INSERT INTO quiz.quiz_sessions (session_id, assessment, course_title, host_email, num_questions, timer_seconds, source_files)"
             " VALUES (%s,%s,%s,%s,%s,%s,%s)",
             (S["id"], KIND_LABEL[kind], COURSE_TITLE, user_email(), len(questions), timer, ", ".join(sorted(selected))))
    return jsonify(ok=True, session_id=S["id"], questions=len(questions))


@app.post("/api/host/next")
def host_next():
    if not is_host():
        return jsonify(error="Only the host can do this"), 403
    with lock:
        tick()
        if S["status"] in ("lobby", "reveal"):
            if S["idx"] + 1 >= len(S["questions"]):
                finish()
            else:
                S["idx"] += 1
                S["status"], S["q_started"] = "question", time.time()
                S["answers"][S["idx"]] = {}
    return jsonify(ok=True, status=S["status"], idx=S["idx"])


@app.post("/api/host/reveal")
def host_reveal():
    if not is_host():
        return jsonify(error="Only the host can do this"), 403
    with lock:
        if S["status"] == "question":
            S["status"] = "reveal"
    return jsonify(ok=True)


@app.post("/api/host/end")
def host_end():
    if not is_host():
        return jsonify(error="Only the host can do this"), 403
    with lock:
        if S["status"] not in ("idle", "finished"):
            finish()
    return jsonify(ok=True)


@app.post("/api/join")
def join():
    name = re.sub(r"\s+", " ", str((request.get_json(force=True) or {}).get("name", ""))).strip()[:40]
    with lock:
        if S["status"] in ("idle", "finished"):
            return jsonify(error="No quiz is open right now. Wait for the host to start one."), 409
        if not name:
            return jsonify(error="Enter your name"), 400
        if any(p["name"].lower() == name.lower() for p in S["players"].values()):
            return jsonify(error="That name is taken; add an initial"), 409
        pid = uuid.uuid4().hex[:16]
        S["players"][pid] = {"name": name, "score": 0, "correct": 0, "answered": 0, "joined": time.time()}
    db_write("INSERT INTO quiz.quiz_attempts (attempt_id, session_id, participant_name) VALUES (%s,%s,%s)", (pid, S["id"], name))
    return jsonify(pid=pid, session_id=S["id"])


@app.post("/api/answer")
def answer():
    body = request.get_json(force=True) or {}
    pid, choice = body.get("pid"), int(body.get("option", 0))
    with lock:
        tick()
        if pid not in S["players"] or S["status"] != "question":
            return jsonify(error="Answers are closed"), 409
        idx = S["idx"]
        if pid in S["answers"][idx]:
            return jsonify(error="Already answered"), 409
        q = S["questions"][idx]
        elapsed = time.time() - S["q_started"]
        correct = choice == q["answer"]
        points = round(500 + 500 * max(0.0, 1 - elapsed / S["timer"])) if correct else 0
        S["answers"][idx][pid] = (choice, points)
        p = S["players"][pid]
        p["score"] += points
        p["correct"] += int(correct)
        p["answered"] += 1
        sid, score, ncorrect, nanswered = S["id"], p["score"], p["correct"], p["answered"]
    db_write("INSERT INTO quiz.quiz_responses (session_id, attempt_id, question_number, question_text, difficulty, selected_option,"
             " correct_option, is_correct, response_ms, points) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
             (sid, pid, idx + 1, q["text"], q["difficulty"], choice, q["answer"], correct, int(elapsed * 1000), points))
    db_write("UPDATE quiz.quiz_attempts SET score=%s, correct_count=%s, answered_count=%s WHERE attempt_id=%s",
             (score, ncorrect, nanswered, pid))
    return jsonify(ok=True)


@app.get("/api/state")
def state():
    pid = request.args.get("pid")
    host = request.args.get("host") == "1" and is_host()
    with lock:
        tick()
        out = {"status": S["status"], "session_id": S["id"], "assessment": KIND_LABEL.get(S["kind"]),
               "idx": S["idx"], "total": len(S["questions"]), "timer": S["timer"],
               "players": len(S["players"]), "leaderboard": leaderboard(), "db_ok": DB["ok"]}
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
            out["db"] = DB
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
<p>Assessment: <select id="kind" onchange="loadFiles(false)"><option value="pre">Pre-Assessment</option><option value="post">Post-Assessment</option></select>
<button class="alt" onclick="loadFiles(true)">Refresh files</button></p>
<div id="files">Loading files…</div><div id="skipped"></div>
<p>Questions: <select id="n"></select> &nbsp; Timer: <select id="timer">__TIMERS__</select> seconds per question</p>
<p><button id="startBtn" onclick="startSession()">Open session</button> <span id="pool" class="muted"></span></p><p id="db" class="muted"></p></div>
<div class="card" id="live"></div>
</main><script>
const MUTE_KEY='quiz_mute_host';let muted=localStorage.getItem(MUTE_KEY)==='1';
__SOUND__ __ESC__
document.getElementById('purl').textContent=location.href.replace(/host\\/?(\\?.*)?$/,'');
async function api(u,b){const r=await fetch(u,b?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}:{});const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j}
function kind(){return document.getElementById('kind').value}
function chosen(){return [...document.querySelectorAll('.bankfile:checked')].map(c=>c.value)}
async function loadFiles(refresh){document.getElementById('files').textContent='Loading files…';
 try{const j=await api('api/host/files?kind='+kind()+(refresh?'&refresh=1':''));
  document.getElementById('files').innerHTML=j.files.length?j.files.map(f=>'<label><input type="checkbox" class="bankfile" checked value="'+esc(f.file)+'" onchange="updatePool()"> '+esc(f.file)+' – '+f.count+' questions (Easy '+f.mix.Easy+', Medium '+f.mix.Medium+', Hard '+f.mix.Hard+')</label>').join('<br>'):'<p class="warn">No question bank files found.</p>';
  document.getElementById('skipped').innerHTML=j.skipped.length?'<p class="muted">Skipped: '+j.skipped.map(s=>esc(s.file)+' ('+esc(s.reason)+')').join('; ')+'</p>':'';
  document.getElementById('db').innerHTML=j.db.ok?'Results are saved to Lakebase.':'<span class="warn">Lakebase not connected: '+esc(j.db.error)+' (quiz still works, results not saved)</span>';
  updatePool()}catch(e){document.getElementById('files').innerHTML='<p class="warn">'+esc(e.message)+'</p>'}}
async function updatePool(){const j=await api('api/host/pool',{kind:kind(),files:chosen()});const sel=document.getElementById('n');let h='';
 for(let i=1;i<=j.size;i++)h+='<option'+(i===Math.min(20,j.size)?' selected':'')+'>'+i+'</option>';sel.innerHTML=h;
 document.getElementById('pool').textContent='Pool: '+j.size+' unique questions';document.getElementById('startBtn').disabled=!j.size}
async function startSession(){try{await api('api/host/start',{kind:kind(),files:chosen(),n:+document.getElementById('n').value,timer:+document.getElementById('timer').value});ac();poll()}catch(e){alert(e.message)}}
async function act(a){try{await api('api/host/'+a,{});poll()}catch(e){alert(e.message)}}
let lastKey='',lastSec=null;
function board(s){return '<h3>Leaderboard</h3><table><tr><th>#</th><th>Name</th><th>Score</th><th>Correct</th></tr>'+s.leaderboard.map(r=>'<tr><td>'+r.rank+'</td><td>'+esc(r.name)+'</td><td>'+r.score+'</td><td>'+r.correct+'</td></tr>').join('')+'</table>'}
function render(s){const v=document.getElementById('live');document.getElementById('setup').style.display=(s.status==='idle'||s.status==='finished')?'':'none';
 if(s.status==='idle'){v.innerHTML='<p class="muted">No session open.</p>';return}
 const key=s.status+s.idx;const secs=Math.ceil(s.remaining||0);
 if(s.status==='question'&&lastSec!==secs){if(secs<=5&&secs>0)tickSnd();lastSec=secs}
 if(key!==lastKey&&(s.status==='reveal'||s.status==='finished'))chime();lastKey=key;
 let h='<h2>'+esc(s.assessment)+' · session '+esc(s.session_id)+'</h2><p class="muted">'+s.players+' participants'+(s.db_ok?'':' · <span class="warn">results not being saved</span>')+'</p>';
 if(s.status==='lobby')h+='<p>Waiting for participants to join…</p><button onclick="act(\\'next\\')">Start question 1</button> <button class="alt" onclick="act(\\'end\\')">End session</button>';
 if(s.status==='question'||s.status==='reveal'){h+='<div style="display:flex;justify-content:space-between"><span class="muted">Question '+(s.idx+1)+' of '+s.total+' · '+esc(s.difficulty)+' · '+s.answered+'/'+s.players+' answered</span><span class="timer">'+(s.status==='question'?secs+'s':'')+'</span></div><div class="q">'+esc(s.question)+'</div>';
  s.options.forEach((o,i)=>{h+='<div class="opt'+(s.status==='reveal'&&s.correct===i+1?' ok':'')+'">'+esc(o)+(s.distribution?' – <b>'+s.distribution[i]+'</b>':'')+'</div>'});
  if(s.status==='reveal')h+='<p>'+esc(s.explanation)+'</p>';
  h+=(s.status==='question'?'<button onclick="act(\\'reveal\\')">Reveal answer</button> ':'<button onclick="act(\\'next\\')">'+(s.idx+1<s.total?'Next question':'Show final results')+'</button> ')+'<button class="alt" onclick="act(\\'end\\')">End session</button>'}
 if(s.status==='finished')h+='<p><b>Session complete.</b></p>';
 v.innerHTML=h+board(s)}
async function poll(){try{render(await api('api/state?host=1'))}catch(e){}}
setMute(muted);loadFiles(false);poll();setInterval(poll,1000);
</script></body></html>"""


def page(template):
    timers = "".join(f'<option{" selected" if t == 30 else ""}>{t}</option>' for t in TIMERS)
    body = (template.replace("__CSS__", BASE_CSS).replace("__SOUND__", SOUND_JS).replace("__ESC__", ESC)
            .replace("__TIMERS__", timers).replace("__TITLE__", html.escape(COURSE_TITLE)))
    return Response(body, mimetype="text/html")


@app.get("/")
def play():
    return page(PLAY_HTML)


@app.get("/host")
def host():
    if not is_host():
        return Response("<h2>Host access only</h2><p>Open the participant page instead: <a href='/'>/</a></p>", status=403, mimetype="text/html")
    return page(HOST_HTML)


threading.Thread(target=init_db, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("DATABRICKS_APP_PORT", "8000")))
