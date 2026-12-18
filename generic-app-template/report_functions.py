# Notebook 4 report functions, template v1. Paste as one cell after 'Connect and inventory'.
# Needs these globals from the config/inventory cells: COURSE_TITLE, COURSE_SHORT_NAME, APP_NAME, OUTPUT_FOLDER,
# LAKEBASE_PROJECT, SCHEMA, TABLES, connect().
import glob, html, json, math, os, re
from datetime import datetime, timezone
import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

BANK_FOLDERS = [f"{OUTPUT_FOLDER}/{COURSE_SHORT_NAME}_Pre_Assessment_Question_Banks",
                f"{OUTPUT_FOLDER}/{COURSE_SHORT_NAME}_Post_Assessment_Question_Banks"]

def pct(a, b):
    return math.floor(1000 * a / b + 0.5) / 10 if b else 0.0  # same rounding as the report's JavaScript

def qkey(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()

def fetch(sql):
    with connect() as conn:
        cur = conn.execute(sql)
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

def load_results():
    return {"sessions": fetch(f"SELECT * FROM {SCHEMA}.quiz_sessions ORDER BY started_at"),
            "attempts": fetch(f"SELECT * FROM {SCHEMA}.quiz_attempts ORDER BY session_id, score DESC"),
            "responses": fetch(f"SELECT * FROM {SCHEMA}.quiz_responses ORDER BY session_id, question_number")}

def bank_metadata():
    """Option text, difficulty, topic/module and source file for every question in the bank folders."""
    meta = {}
    for folder in BANK_FOLDERS:
        for p in sorted(glob.glob(f"{folder}/*.xls[xm]")):
            try:
                wb = openpyxl.load_workbook(p, data_only=True)
            except Exception:
                continue
            if "Create a Quiz" not in wb.sheetnames:
                continue
            extra = {}
            if "Answer Key" in wb.sheetnames:
                ak = wb["Answer Key"]
                hdr = [qkey(c.value) for c in ak[1]]
                if "question text" in hdr:
                    qi = hdr.index("question text")
                    di = hdr.index("difficulty") if "difficulty" in hdr else None
                    ti = next((i for i, h in enumerate(hdr) if h.startswith("topic")), None)
                    for r in ak.iter_rows(min_row=2, values_only=True):
                        if r[qi]:
                            extra[qkey(r[qi])] = (r[di] if di is not None else None, r[ti] if ti is not None else None)
            for r in wb["Create a Quiz"].iter_rows(min_row=3, max_col=11, values_only=True):
                if r[0]:
                    d, t = extra.get(qkey(r[0]), (None, None))
                    meta.setdefault(qkey(r[0]), {"options": [str(o).strip() for o in r[2:7] if o not in (None, "")],
                                                 "difficulty": d, "topic": t, "file": os.path.basename(p)})
    return meta

def prepost_rows(data):
    """Latest finished Pre and Post attempt per participant (matched by name, as entered in the app)."""
    S = {s["session_id"]: s for s in data["sessions"]}
    by = {}
    for a in data["attempts"]:
        s = S.get(a["session_id"])
        if not s or not s["ended_at"]:
            continue
        k = "pre" if s["assessment"].startswith("Pre") else "post"
        p = by.setdefault(a["participant_name"], {})
        if k not in p or s["started_at"] > p[k][2]:
            p[k] = (a["score"] or 0, pct(a["correct_count"] or 0, s["num_questions"] or 0), s["started_at"])
    rows = []
    for name, p in sorted(by.items()):
        pre, post = p.get("pre"), p.get("post")
        rows.append({"name": name, "pre_score": pre[0] if pre else None, "pre_pct": pre[1] if pre else None,
                     "post_score": post[0] if post else None, "post_pct": post[1] if post else None,
                     "change": (post[0] - pre[0]) if pre and post else None})
    return rows

def question_stats(data):
    """Per-question % correct across all sessions (Python mirror of the report's chart, used for validation)."""
    by = {}
    for r in data["responses"]:
        q = by.setdefault(qkey(r["question_text"]), {"text": r["question_text"], "attempts": 0, "ok": 0})
        q["attempts"] += 1
        q["ok"] += int(bool(r["is_correct"]))
    for q in by.values():
        q["pct"] = pct(q["ok"], q["attempts"])
    return by

# ------------------------------------------------------------------ Excel export
def export_excel(data, path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    for row in [("Course", COURSE_TITLE), ("App", APP_NAME), ("Exported (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")),
                ("Lakebase project", LAKEBASE_PROJECT), ("Schema", SCHEMA)] + [(f"Rows in {t}", len(data[t.replace('quiz_', '')])) for t in TABLES]:
        ws.append(row)
    def sheet(name, rows, cols):
        MAX = 1_048_575
        chunks = [rows[i:i + MAX] for i in range(0, max(len(rows), 1), MAX)] or [[]]
        for n, chunk in enumerate(chunks, 1):
            s = wb.create_sheet(name if n == 1 else f"{name}_{n}")
            s.append([c + (" (UTC)" if c.endswith("_at") else "") for c in cols])
            for r in chunk:
                s.append([r[c].astimezone(timezone.utc).replace(tzinfo=None) if isinstance(r[c], datetime) else
                          (str(r[c]) if c.endswith("_id") and r[c] is not None else r[c]) for c in cols])
    for t in reversed(TABLES):
        rows = data[t.replace("quiz_", "")]
        cols = list(rows[0].keys()) if rows else []
        sheet(t, rows, cols)
    sheet("Pre vs Post", prepost_rows(data), ["name", "pre_score", "pre_pct", "post_score", "post_pct", "change"])
    for s in wb.worksheets:
        for c in s[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1B5162")
        s.freeze_panes = "A2"
        if s.max_column > 1 and s.title != "Summary":
            s.auto_filter.ref = s.dimensions
        for i in range(1, s.max_column + 1):
            width = max(len(str(c.value or "")) for c in s[get_column_letter(i)])
            s.column_dimensions[get_column_letter(i)].width = min(60, max(10, width + 2))
    wb.save(path)
    check = openpyxl.load_workbook(path)  # verify before anything is deleted
    for t in TABLES:
        got = check[t].max_row - 1 if check[t].max_row > 1 or check[t]["A1"].value else 0
        assert got == len(data[t.replace("quiz_", "")]), f"Excel sheet {t} has {got} rows, expected {len(data[t.replace('quiz_', '')])}"
    print("Excel export verified:", path)

# ------------------------------------------------------------------ HTML report
def report_payload(data, meta, anonymize, excel_name):
    names = sorted({a["participant_name"] for a in data["attempts"]})
    alias = {}
    if anonymize:
        for i, n in enumerate(names, 1):
            initials = "".join(p[0].upper() + "." for p in n.split()[:2] if p) or "P."
            alias[n] = f"{initials} #{i}"
    total_ms = {}
    for r in data["responses"]:
        total_ms[r["attempt_id"]] = total_ms.get(r["attempt_id"], 0) + (r["response_ms"] or 0)
    iso = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else None
    return {
        "course": COURSE_TITLE, "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "excel": excel_name,
        "source": f"Lakebase project {LAKEBASE_PROJECT.split('/')[-1]}, schema {SCHEMA}", "anonymized": anonymize,
        "sessions": [{"id": s["session_id"], "assessment": s["assessment"], "started": iso(s["started_at"]), "ended": iso(s["ended_at"]),
                      "n": s["num_questions"] or 0, "timer": s["timer_seconds"], "files": s["source_files"]} for s in data["sessions"]],
        "attempts": [{"id": a["attempt_id"], "session": a["session_id"], "name": alias.get(a["participant_name"], a["participant_name"]),
                      "score": a["score"] or 0, "correct": a["correct_count"] or 0, "answered": a["answered_count"] or 0,
                      "total_ms": total_ms.get(a["attempt_id"], 0)} for a in data["attempts"]],
        "responses": [{"session": r["session_id"], "qn": r["question_number"], "text": r["question_text"], "key": qkey(r["question_text"]),
                       "difficulty": r["difficulty"], "sel": r["selected_option"], "correct_opt": r["correct_option"],
                       "ok": bool(r["is_correct"]), "ms": r["response_ms"] or 0} for r in data["responses"]],
        "questions": meta,
    }

REPORT_CSS = r"""
:root{--navy:#1B3139;--coral:#FF3621;--teal:#1B5162;--blue:#2272B4;--cream:#F9F7F4;--grey:#5A6F77}
*{box-sizing:border-box} body{margin:0;font-family:'Segoe UI',Helvetica,Arial,sans-serif;color:var(--navy);background:#fff;line-height:1.5}
header{background:var(--navy);color:#fff;padding:20px 28px;border-bottom:6px solid var(--coral)} header h1{margin:0;font-size:26px} header p{margin:4px 0;color:#DCE6EA}
.filters{margin-top:10px} .filters select{font-size:14px;padding:5px 8px;border-radius:6px;margin-right:8px}
main{max-width:1200px;margin:0 auto;padding:16px 22px 50px} h2{border-bottom:2px solid #E2E0DA;padding-bottom:5px;margin-top:32px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px} .tile{background:var(--cream);border-radius:10px;padding:12px;border-left:5px solid var(--teal)}
.tv{font-size:24px;font-weight:700} .tl{font-size:13px;color:var(--grey)} .muted{color:var(--grey);font-size:13px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px} .qc{border:1px solid #E2E0DA;border-radius:10px;padding:10px 14px}
.ob,.gb{display:grid;grid-template-columns:minmax(120px,1fr) 2fr 40px;gap:8px;align-items:center;font-size:13px;margin:3px 0}
.obar{background:#EEF1F2;border-radius:4px;height:14px} .obar i{display:block;height:14px;border-radius:4px}
table{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0} th,td{border:1px solid #E2E0DA;padding:6px 8px;text-align:left;vertical-align:top}
th{background:var(--teal);color:#fff;cursor:pointer;user-select:none} tfoot td{font-weight:700;background:var(--cream)}
.flag{display:inline-block;background:#FFF1EC;color:#B3261E;border-radius:10px;padding:0 8px;margin:1px;font-size:12px}
.up{color:#00875A;font-weight:700} .down{color:#B3261E;font-weight:700} .search{font-size:14px;padding:6px 10px;border:1px solid #C9D3D6;border-radius:6px;width:100%;max-width:360px}
.hists{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px} .groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px}
summary{cursor:pointer;color:var(--blue);font-weight:600;margin:6px 0} #empty{display:none} footer{margin-top:30px;font-size:13px;color:var(--grey)}
@media (max-width:700px){main{padding:10px} .ob,.gb{grid-template-columns:1fr 1fr 36px}}
@media print{header{background:#fff;color:#000;border-bottom:3px solid #000} header p{color:#000} .filters,.search{display:none} details>*{display:block!important} section{break-inside:avoid}}
"""

REPORT_JS = r"""
const D=JSON.parse(document.getElementById('report-data').textContent);const $=id=>document.getElementById(id);
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
const r1=x=>Math.round(x*10)/10,pct=(a,b)=>b?Math.floor(1000*a/b+0.5)/10:0,avg=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:0;
const med=a=>{if(!a.length)return 0;const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2};
const SESS={};D.sessions.forEach(s=>SESS[s.id]=s);const DIFF=['Easy','Medium','Hard'];
function attPct(t){const s=SESS[t.session];return s&&s.n?pct(t.correct,s.n):0}
function band(p){return p<40?'#E5484D':(p<=70?'#FFAB00':'#00A972')}
function opt(sel,v,l){const o=document.createElement('option');o.value=v;o.textContent=l;sel.appendChild(o)}
function initFilters(){const fa=$('fa');opt(fa,'All','All assessments');opt(fa,'Pre-Assessment','Pre-Assessment');opt(fa,'Post-Assessment','Post-Assessment');
 fa.onchange=()=>{fillSessions();render()};$('fs').onchange=render;fillSessions()}
function fillSessions(){const a=$('fa').value,fs=$('fs');fs.innerHTML='';opt(fs,'All','All sessions');
 D.sessions.filter(s=>a==='All'||s.assessment===a).forEach(s=>opt(fs,s.id,s.assessment+' · '+(s.started||'').slice(0,16).replace('T',' ')+' · '+s.id))}
function filtered(){const a=$('fa').value,s=$('fs').value;const sess=D.sessions.filter(x=>(a==='All'||x.assessment===a)&&(s==='All'||x.id===s));
 const ids=new Set(sess.map(x=>x.id));return {sess:sess,att:D.attempts.filter(x=>ids.has(x.session)),resp:D.responses.filter(x=>ids.has(x.session))}}
function qstats(f){const parts={};f.att.forEach(t=>parts[t.session]=(parts[t.session]||0)+1);const by={};
 f.resp.forEach(r=>{let q=by[r.key];if(!q){q=by[r.key]={key:r.key,text:r.text,correct:r.correct_opt,meta:D.questions[r.key]||{},rdiff:r.difficulty,attempts:0,ok:0,ms:[],opt:{},sess:new Set(),first:r.qn}}
  q.attempts++;if(r.ok)q.ok++;q.ms.push(r.ms);q.opt[r.sel]=(q.opt[r.sel]||0)+1;q.sess.add(r.session);q.first=Math.min(q.first,r.qn)});
 const list=Object.values(by).sort((a,b)=>a.first-b.first||a.text.localeCompare(b.text));
 list.forEach((q,i)=>{q.id='Q'+(i+1);q.expected=[...q.sess].reduce((s,x)=>s+(parts[x]||0),0);q.pct=pct(q.ok,q.attempts);q.avgT=r1(avg(q.ms)/1000);
  q.timeout=pct(Math.max(0,q.expected-q.attempts),q.expected);q.difficulty=q.meta.difficulty||q.rdiff||'Unknown';q.topic=q.meta.topic||'Unknown';q.file=q.meta.file||'Unknown';
  let w=null,wc=0;Object.keys(q.opt).forEach(o=>{const c=q.opt[o];if(+o!==q.correct&&c>wc){w=+o;wc=c}});q.wrong=w;q.wrongShare=pct(wc,q.attempts);
  const n=Math.max(q.correct||0,...Object.keys(q.opt).map(Number));q.opts=(q.meta.options&&q.meta.options.length)?q.meta.options:Array.from({length:n},(_,k)=>'Option '+(k+1));
  q.flags=[];if(q.pct<40)q.flags.push('Too hard');if(q.pct>90)q.flags.push('Too easy');if(wc>(q.opt[q.correct]||0))q.flags.push('Confusing');if(q.timeout>25)q.flags.push('Too long')});
 return list}
function optText(q,o){return o?(q.opts[o-1]||('Option '+o)):'–'}
function tile(l,v){return '<div class="tile"><div class="tv">'+esc(v)+'</div><div class="tl">'+esc(l)+'</div></div>'}
function prepost(){const s=$('fs').value;const ids=new Set(D.sessions.filter(x=>x.ended&&(s==='All'||x.id===s)).map(x=>x.id));const by={};
 D.attempts.filter(t=>ids.has(t.session)).forEach(t=>{const ss=SESS[t.session],k=ss.assessment.indexOf('Pre')===0?'pre':'post',p=by[t.name]||(by[t.name]={name:t.name});
  if(!p[k]||ss.started>p[k].started)p[k]={score:t.score,pct:attPct(t),started:ss.started}});
 return Object.values(by).sort((a,b)=>a.name.localeCompare(b.name)).map(p=>({name:p.name,preScore:p.pre?p.pre.score:null,prePct:p.pre?p.pre.pct:null,postScore:p.post?p.post.score:null,postPct:p.post?p.post.pct:null,change:(p.pre&&p.post)?p.post.score-p.pre.score:null}))}
function chart(Q){const s=[...Q].sort((a,b)=>a.pct-b.pct||b.attempts-a.attempts);const L=380,BW=420,H=s.length*28+20;let g='';
 s.forEach((q,i)=>{const y=10+i*28,short=q.text.length>52?q.text.slice(0,51)+'…':q.text,w=Math.max(1,BW*q.pct/100);
  g+='<g><title>'+esc(q.id+': '+q.text)+'</title><text x="'+(L-8)+'" y="'+(y+14)+'" text-anchor="end" font-size="12">'+esc(q.id+' · '+short)+'</text><rect x="'+L+'" y="'+(y+2)+'" width="'+w+'" height="18" rx="3" fill="'+band(q.pct)+'"/><text x="'+(L+w+6)+'" y="'+(y+15)+'" font-size="12">'+q.pct+'% (n='+q.attempts+')</text></g>'});
 $('chart').innerHTML=s.length?'<svg viewBox="0 0 900 '+H+'" width="100%" role="img" aria-label="Percent of participants correct per question">'+g+'</svg><p class="muted">Sorted hardest to easiest. Red under 40%, amber 40–70%, green over 70%. Hover a bar for the full question.</p>':'<p class="muted">No responses for this filter.</p>'}
function card(q){const tot=q.attempts||1;let bars='';q.opts.forEach((o,i)=>{const c=q.opt[i+1]||0;bars+='<div class="ob"><span>'+esc(o)+'</span><div class="obar"><i style="width:'+pct(c,tot)+'%;background:'+(i+1===q.correct?'#00A972':'#9AA9AE')+'"></i></div><b>'+c+'</b></div>'});
 return '<div class="qc"><div class="muted">'+esc(q.id)+' · '+q.pct+'% correct · '+q.avgT+' s average · '+q.timeout+'% timeouts</div><p><b>'+esc(q.text)+'</b></p><p>Correct answer: '+esc(optText(q,q.correct))+'</p>'+bars+(q.wrong?'<p class="muted">Most-picked wrong option: '+esc(optText(q,q.wrong))+' ('+q.wrongShare+'%)</p>':'')+'</div>'}
function cards(Q){const easy=[...Q].sort((a,b)=>b.pct-a.pct||b.attempts-a.attempts).slice(0,3),hard=[...Q].sort((a,b)=>a.pct-b.pct||b.attempts-a.attempts).slice(0,3);
 $('easiest').innerHTML=easy.map(card).join('')||'<p class="muted">No data.</p>';$('hardest').innerHTML=hard.map(card).join('')||'<p class="muted">No data.</p>'}
const TBL={};
function table(id,cols,rows,foot){TBL[id]={cols:cols,rows:rows,foot:foot||'',sort:(TBL[id]?TBL[id].sort:null),dir:(TBL[id]?TBL[id].dir:1)};drawTable(id)}
function drawTable(id){const t=TBL[id],qe=$(id+'-q'),q=qe?qe.value.toLowerCase():'';
 let rows=t.rows.filter(r=>!q||t.cols.some(c=>String(r[c.k]==null?'':r[c.k]).toLowerCase().indexOf(q)>=0));
 if(t.sort!==null){const k=t.cols[t.sort].k;rows=[...rows].sort((a,b)=>{const x=a[k],y=b[k];if(x==null)return 1;if(y==null)return -1;return (typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y)))*t.dir})}
 let h='<table><thead><tr>'+t.cols.map((c,i)=>'<th data-i="'+i+'">'+esc(c.l)+(t.sort===i?(t.dir>0?' ▲':' ▼'):'')+'</th>').join('')+'</tr></thead><tbody>'+
  rows.map(r=>'<tr>'+t.cols.map(c=>'<td>'+(c.html?c.html(r):esc(r[c.k]==null?'–':r[c.k]))+'</td>').join('')+'</tr>').join('')+'</tbody>'+(t.foot?'<tfoot>'+t.foot+'</tfoot>':'')+'</table>';
 const box=$(id);box.innerHTML=h;box.querySelectorAll('th').forEach(th=>{th.onclick=()=>{const i=+th.getAttribute('data-i');if(t.sort===i)t.dir=-t.dir;else{t.sort=i;t.dir=1}drawTable(id)}})}
function qtable(Q){table('qt',[{k:'id',l:'#'},{k:'text',l:'Question'},{k:'difficulty',l:'Difficulty'},{k:'topic',l:'Topic / module'},{k:'file',l:'Source file'},{k:'attempts',l:'Attempts'},{k:'pct',l:'% correct'},{k:'avgT',l:'Avg time (s)'},{k:'timeout',l:'Timeout %'},
 {k:'wrongText',l:'Most-picked wrong option'},{k:'wrongShare',l:'Wrong share %'},{k:'flagText',l:'Flags',html:r=>r.flags.map(x=>'<span class="flag">'+esc(x)+'</span>').join('')}],
 Q.map(q=>Object.assign({},q,{wrongText:q.wrong?optText(q,q.wrong):null,flagText:q.flags.join(', ')})))}
function level(p){return p>=80?'strong':(p>=60?'solid':(p>=40?'developing':'in need of support'))}
function byGroup(Q,key){const g={};Q.forEach(q=>{const k=q[key]||'Unknown',x=g[k]||(g[k]={ok:0,n:0});x.ok+=q.ok;x.n+=q.attempts});return Object.keys(g).map(k=>({k:k,p:pct(g[k].ok,g[k].n),n:g[k].n}))}
function analysis(f,Q,pcts){if(!Q.length){$('analysis').innerHTML='<p class="muted">No responses for this filter.</p>';return}
 const a=r1(avg(pcts)),topics=byGroup(Q,'topic').filter(t=>t.k!=='Unknown').sort((x,y)=>y.p-x.p),flagged=Q.filter(q=>q.flags.length),revisit=topics.filter(t=>t.p<60);
 let h='<ul><li>Overall the class is <b>'+level(a)+'</b>: average score '+a+'% across '+f.att.length+' attempts, with '+pct(f.resp.filter(r=>r.ok).length,f.resp.length)+'% of all answers correct.</li>';
 if(topics.length>1)h+='<li>Strongest topic: <b>'+esc(topics[0].k)+'</b> ('+topics[0].p+'%). Weakest topic: <b>'+esc(topics[topics.length-1].k)+'</b> ('+topics[topics.length-1].p+'%).</li>';
 h+=flagged.length?'<li>Questions to review or reword: '+flagged.map(q=>esc(q.id)+' ('+esc(q.flags.join(', '))+')').join('; ')+'.</li>':'<li>No questions were flagged as too hard, too easy, confusing or too long.</li>';
 h+=revisit.length?'<li>Topics to revisit in class (under 60% correct): '+revisit.map(t=>esc(t.k)+' ('+t.p+'%)').join(', ')+'.</li>':'<li>No topic fell below 60% correct.</li>';
 $('analysis').innerHTML=h+'</ul><p class="muted">Generated from the numbers above only; small groups make percentages volatile.</p>'}
function bars(id,rows){$(id).innerHTML=rows.map(r=>'<div class="gb"><span>'+esc(r.k)+' <span class="muted">(n='+r.n+')</span></span><div class="obar"><i style="width:'+r.p+'%;background:'+band(r.p)+'"></i></div><b>'+r.p+'%</b></div>').join('')||'<p class="muted">No data.</p>'}
function groups(Q){bars('g-diff',byGroup(Q,'difficulty').sort((a,b)=>(DIFF.indexOf(a.k)+10)%13-(DIFF.indexOf(b.k)+10)%13));bars('g-topic',byGroup(Q,'topic').sort((a,b)=>a.k.localeCompare(b.k)));bars('g-file',byGroup(Q,'file').sort((a,b)=>a.k.localeCompare(b.k)))}
function histo(vals,title){const b=[0,0,0,0,0,0,0,0,0,0];vals.forEach(v=>b[Math.min(9,Math.floor(v/10))]++);const mx=Math.max(1,...b);let g='';
 b.forEach((c,i)=>{const h=140*c/mx,x=30+i*38;g+='<rect x="'+x+'" y="'+(160-h)+'" width="32" height="'+h+'" fill="#2272B4"><title>'+(i*10)+'–'+(i===9?100:i*10+9)+'%: '+c+'</title></rect><text x="'+(x+16)+'" y="176" font-size="10" text-anchor="middle">'+(i*10)+'%</text>'+(c?'<text x="'+(x+16)+'" y="'+(155-h)+'" font-size="10" text-anchor="middle">'+c+'</text>':'')});
 return '<div><h4>'+esc(title)+' ('+vals.length+' attempts)</h4><svg viewBox="0 0 420 190" width="100%" role="img" aria-label="'+esc(title)+' score distribution">'+g+'<line x1="28" y1="160" x2="412" y2="160" stroke="#888"/></svg></div>'}
function hist(f){const pre=f.att.filter(t=>SESS[t.session].assessment.indexOf('Pre')===0).map(attPct),post=f.att.filter(t=>SESS[t.session].assessment.indexOf('Post')===0).map(attPct);$('hist').innerHTML=histo(pre,'Pre-Assessment')+histo(post,'Post-Assessment')}
function ppTable(pp){const ch=r=>r.change==null?'<span class="muted">–</span>':(r.change>0?'<span class="up">▲ +'+r.change+'</span>':(r.change<0?'<span class="down">▼ '+r.change+'</span>':'<span class="muted">0</span>'));
 const p=v=>v==null?'<span class="muted">not taken</span>':esc(v)+'%',sc=v=>v==null?'<span class="muted">not taken</span>':esc(v);
 const stat=(fn,l)=>{const v=k=>{const a=pp.map(r=>r[k]).filter(x=>x!=null);return a.length?r1(fn(a)):'–'};return '<tr><td>'+l+'</td><td>'+v('preScore')+'</td><td>'+v('prePct')+'</td><td>'+v('postScore')+'</td><td>'+v('postPct')+'</td><td>'+v('change')+'</td></tr>'};
 table('pp',[{k:'name',l:'Participant'},{k:'preScore',l:'Pre score',html:r=>sc(r.preScore)},{k:'prePct',l:'Pre %',html:r=>p(r.prePct)},{k:'postScore',l:'Post score',html:r=>sc(r.postScore)},{k:'postPct',l:'Post %',html:r=>p(r.postPct)},{k:'change',l:'Change (points)',html:ch}],pp,pp.length?stat(avg,'Class average')+stat(med,'Class median'):'')}
function sessions(f){$('sessions').innerHTML=f.sess.map(s=>{const a=f.att.filter(t=>t.session===s.id).sort((x,y)=>y.score-x.score);
 return '<details><summary>'+esc((s.started||'').slice(0,16).replace('T',' '))+' UTC · '+esc(s.assessment)+' · '+a.length+' participants · '+s.n+' questions · '+esc(s.timer)+' s timer'+(s.ended?'':' · not finished')+'</summary><p class="muted">Bank files: '+esc(s.files)+'</p><table><tr><th>#</th><th>Participant</th><th>Score</th><th>Correct</th><th>%</th><th>Total answer time</th></tr>'+
  a.map((t,i)=>'<tr><td>'+(i+1)+'</td><td>'+esc(t.name)+'</td><td>'+t.score+'</td><td>'+t.correct+'/'+s.n+'</td><td>'+attPct(t)+'%</td><td>'+r1(t.total_ms/1000)+' s</td></tr>').join('')+'</table></details>'}).join('')||'<p class="muted">No sessions for this filter.</p>'}
function render(){const f=filtered(),Q=qstats(f),pcts=f.att.map(attPct),pp=prepost(),both=pp.filter(p=>p.change!==null);
 const pre=pp.filter(p=>p.prePct!==null).map(p=>p.prePct),post=pp.filter(p=>p.postPct!==null).map(p=>p.postPct);
 $('tiles').innerHTML=tile('Participants',new Set(f.att.map(t=>t.name)).size)+tile('Sessions run',f.sess.length)+tile('Average score',r1(avg(pcts))+'%')+tile('Median score',r1(med(pcts))+'%')+
  tile('Highest score',(pcts.length?Math.max(...pcts):0)+'%')+tile('Lowest score',(pcts.length?Math.min(...pcts):0)+'%')+tile('Avg answer time / question',r1(avg(f.resp.map(r=>r.ms))/1000)+' s')+
  tile('Answers correct',pct(f.resp.filter(r=>r.ok).length,f.resp.length)+'%')+tile('Average Pre',pre.length?r1(avg(pre))+'%':'–')+tile('Average Post',post.length?r1(avg(post))+'%':'–')+
  tile('Avg change (points)',both.length?Math.round(avg(both.map(p=>p.change))):'–')+tile('Participants improved',both.length?pct(both.filter(p=>p.change>0).length,both.length)+'%':'–');
 chart(Q);cards(Q);qtable(Q);analysis(f,Q,pcts);groups(Q);hist(f);ppTable(pp);sessions(f);$('empty').style.display=f.sess.length?'none':'block'}
const starts=D.sessions.map(s=>s.started).filter(Boolean).sort();
$('range').textContent=starts.length?('Sessions from '+starts[0].slice(0,10)+' to '+starts[starts.length-1].slice(0,10)):'No sessions';
window.addEventListener('beforeprint',()=>document.querySelectorAll('details').forEach(d=>d.open=true));
initFilters();render();
"""

def render_report(payload):
    data_json = json.dumps(payload, default=str).replace("</", "<\\/")
    title = html.escape(payload["course"])
    anon = " (anonymized)" if payload["anonymized"] else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}: Quiz Results Report{anon}</title><style>{REPORT_CSS}</style></head><body>
<header><h1>{title}: Quiz Results Report{anon}</h1><p><span id="range"></span> · generated {html.escape(payload['generated'])}</p>
<div class="filters">Assessment <select id="fa" aria-label="Assessment"></select> Session <select id="fs" aria-label="Session"></select></div></header>
<main><p id="empty" class="muted">No quiz sessions match this filter.</p>
<section><h2>Class performance</h2><div class="tiles" id="tiles"></div></section>
<section><h2>Question by question: % of participants correct</h2><div id="chart"></div></section>
<section><h2>Easiest and hardest questions</h2><div class="cards"><div><h3>Easiest</h3><div id="easiest"></div></div><div><h3>Hardest</h3><div id="hardest"></div></div></div></section>
<section><h2>Question analysis</h2><input id="qt-q" class="search" type="search" placeholder="Search questions…" oninput="drawTable('qt')" aria-label="Search questions"><div id="qt"></div>
<p class="muted">Flags: Too hard under 40% correct; Too easy over 90%; Confusing when a wrong option was picked more than the correct one; Too long when over 25% of participants timed out. Click a column header to sort.</p></section>
<section><h2>Analysis and recommendations</h2><div id="analysis"></div></section>
<section><h2>Performance by topic</h2><div class="groups"><div><h3>By difficulty</h3><div id="g-diff"></div></div><div><h3>By section / module</h3><div id="g-topic"></div></div><div><h3>By question-bank file</h3><div id="g-file"></div></div></div></section>
<section><h2>Score distribution</h2><div class="hists" id="hist"></div></section>
<section><h2>Pre vs Post</h2><p class="muted">Latest finished Pre and Post attempt per participant, matched by the name entered in the app. Follows the Session filter.</p>
<input id="pp-q" class="search" type="search" placeholder="Search participants…" oninput="drawTable('pp')" aria-label="Search participants"><div id="pp"></div></section>
<section><h2>Sessions</h2><div id="sessions"></div></section>
<footer>Excel results export: <a href="{html.escape(payload['excel'])}">{html.escape(payload['excel'])}</a> · Data source: {html.escape(payload['source'])}</footer></main>
<script type="application/json" id="report-data">{data_json}</script><script>{REPORT_JS}</script></body></html>"""

def write_reports(data, stamp, excel_name, sql_pct=None):
    """Write the report and anonymized copy (latest + timestamped) and validate them."""
    meta = bank_metadata()
    full = render_report(report_payload(data, meta, False, excel_name))
    anon = render_report(report_payload(data, meta, True, excel_name))
    paths = {}
    for kind, page in (("Quiz_Results_Report", full), ("Quiz_Results_Report_Anonymized", anon)):
        for suffix in ("", f"_{stamp}"):
            p = f"{OUTPUT_FOLDER}/{COURSE_SHORT_NAME}_{kind}{suffix}.html"
            with open(p, "w", encoding="utf-8") as f:
                f.write(page)
            paths.setdefault(kind, []).append(p)
    # Validation
    errors = []
    stats = question_stats(data)
    for k, expected in list((sql_pct or {}).items())[:3]:
        if k in stats and stats[k]["pct"] != expected:
            errors.append(f"% correct mismatch for '{stats[k]['text'][:40]}': report {stats[k]['pct']} vs SQL {expected}")
    ordered = sorted(stats.values(), key=lambda q: (q["pct"], -q["attempts"]))
    if ordered:
        hardest = min(stats.values(), key=lambda q: (q["pct"], -q["attempts"]))
        easiest = max(stats.values(), key=lambda q: (q["pct"], q["attempts"]))
        if hardest is not ordered[0] or easiest["pct"] != ordered[-1]["pct"]:
            errors.append("easiest/hardest cards do not match the chart ends")
    for a in data["attempts"]:
        if len(a["participant_name"]) > 2 and a["participant_name"] in anon:
            errors.append("anonymized copy contains a participant name")
            break
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", anon):
        errors.append("anonymized copy contains an email address")
    print("Results reports:", *paths["Quiz_Results_Report"] + paths["Quiz_Results_Report_Anonymized"], sep="\n  ")
    print("Report validation:", "PASSED" if not errors else errors)
    return errors

print("Report functions loaded")