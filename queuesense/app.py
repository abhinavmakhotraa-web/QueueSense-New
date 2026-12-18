import os, uuid, json
from pathlib import Path
from flask import Flask, request, redirect, url_for, flash, jsonify, render_template_string
from dotenv import load_dotenv
import joblib
from .db import init_db, connect
from .ml import predict_models
from .rules import assess

BASE=Path(__file__).resolve().parent.parent
load_dotenv(BASE/'.env')
app=Flask(__name__)
app.config.update(SECRET_KEY=os.getenv('FLASK_SECRET_KEY') or os.urandom(32),MAX_CONTENT_LENGTH=64*1024)
os.environ.setdefault('DATABASE_PATH',str(BASE/'instance'/'queuesense.db'))
init_db()
MODEL_DIR=Path(os.getenv('MODEL_DIR',str(BASE/'models')))
if not MODEL_DIR.is_absolute(): MODEL_DIR=BASE/MODEL_DIR
MODEL_PATH=MODEL_DIR/'queuesense_models.joblib'
_bundle=None

def get_bundle():
    global _bundle
    if _bundle is None and MODEL_PATH.exists(): _bundle=joblib.load(MODEL_PATH)
    return _bundle

def predict(record):
    safety=assess(record); bundle=get_bundle(); model_level=4; model_dep='General Medicine'; confidence=0.0; model_flags=[]
    if bundle:
        try:model_level,model_dep,confidence,model_flags=predict_models(record,bundle)
        except Exception: bundle=None
    if safety['abstain']:
        return {'level':None,'department':'Nurse assessment required','flags':safety['flags'],'confidence':confidence,'abstain':True,'reasons':['Insufficient intake information'],'model_level':model_level,'model_department':model_dep}
    level=safety['level'] if safety['level'] is not None else model_level
    department='Emergency/Casualty' if level<=2 else (model_dep if bundle else 'General Medicine')
    return {'level':int(level),'department':department,'flags':sorted(set(safety['flags']+model_flags)),'confidence':confidence,'abstain':False,'reasons':safety['reasons'] or ['Model recommendation; clinician confirmation required'],'model_level':model_level,'model_department':model_dep}

PAGE="""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>QueueSense</title><style>
*{box-sizing:border-box}body{margin:0;background:#0b1220;color:#e5edf8;font:15px system-ui}header{padding:22px 6%;background:#111d31;border-bottom:1px solid #26364d}h1{margin:0;color:#65e0c2}small{color:#9fb0c6}.wrap{max-width:1150px;margin:30px auto;padding:0 20px}.nav{display:flex;gap:12px;margin:20px 0;flex-wrap:wrap}a,button{background:#1b2d45;color:#dce9f8;padding:10px 15px;border:1px solid #36516f;border-radius:9px;text-decoration:none;cursor:pointer}.card{background:#121f33;border:1px solid #293d57;border-radius:15px;padding:20px;margin:15px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:13px}label{display:block;color:#aebed1;font-size:13px;margin-bottom:5px}input,select,textarea{width:100%;padding:11px;border-radius:8px;border:1px solid #38506c;background:#0b1627;color:#fff}textarea{min-height:80px}.primary{background:#087e72;border:0}.danger{color:#ffad9c}.muted{color:#9fb0c6}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:11px;border-bottom:1px solid #293d57} .pill{padding:4px 9px;border-radius:20px;background:#253b58} .flash{color:#ffd18b}
</style></head><body><header><h1>QueueSense</h1><small>OPD intake · priority queue · clinician-in-the-loop decision support</small></header><main class=wrap><nav class=nav><a href="/">Live queue</a><a href="/intake">New intake</a><a href="/analytics">Analytics</a><a href="/api/health">System health</a></nav>{% with messages=get_flashed_messages() %}{% for m in messages %}<p class=flash>{{m}}</p>{% endfor %}{% endwith %}{{body|safe}}<p class=muted><b>Hackathon prototype only.</b> Not clinically validated. Never enter real patient information or use predictions to make care decisions. Clinician assessment is required.</p></main></body></html>"""

@app.get('/')
def dashboard():
    with connect() as c:
        rows=c.execute("SELECT * FROM patients WHERE status!='Discharged' ORDER BY CASE WHEN level IS NULL THEN 6 ELSE level END,created_at").fetchall()
    body="""<div class=card><h2>Current OPD queue</h2><p class=muted>Priority suggestions are informational only and require clinician review.</p><table><tr><th>Visit</th><th>Patient</th><th>Age</th><th>Level</th><th>Department</th><th>Status</th><th>Update</th></tr>{% for p in rows %}<tr><td>{{p.visit_id}}</td><td>{{p.name}}</td><td>{{p.age}}</td><td>{{p.level if p.level else 'Review'}}</td><td>{{p.department}}</td><td>{{p.status}}</td><td><form method=post action="/patient/{{p.id}}/status"><select name=status><option>Waiting</option><option>In consultation</option><option>Discharged</option></select><button>Save</button></form></td></tr>{% else %}<tr><td colspan=7>No visits yet.</td></tr>{% endfor %}</table></div>"""
    return render_template_string(PAGE,body=render_template_string(body,rows=rows))

@app.route('/intake',methods=['GET','POST'])
def intake():
    if request.method=='POST':
        r={k:request.form.get(k,'').strip() for k in ['name','age_years','sex','pregnant','arrival_mode','bp_systolic','bp_diastolic','pulse_bpm','temp_c','spo2_pct','chief_complaint','known_conditions','current_medications']}
        try:
            age=float(r['age_years'] or 0)
            if not 0<=age<=120: raise ValueError
            for key in ['bp_systolic','bp_diastolic','pulse_bpm','temp_c','spo2_pct']:
                if r[key]: float(r[key])
        except ValueError:
            flash('Enter a valid age and numeric vital values.'); return redirect(url_for('intake'))
        r['age_years']=age; r['age_months']=request.form.get('age_months','') or 999
        p=predict(r); visit='QS-'+uuid.uuid4().hex[:8].upper()
        with connect() as c:
            c.execute('INSERT INTO patients(visit_id,name,age,sex,complaint,level,department,flags,confidence,model_level,model_department,reasons) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(visit,r['name'],int(age),r['sex'],r['chief_complaint'],p['level'],p['department'],';'.join(p['flags']),p['confidence'],p['model_level'],p['model_department'],json.dumps(p['reasons'])))
        body="""<div class=card><h2>Intake recorded · {{visit}}</h2><h3>Suggested level: {{p.level if p.level else 'Nurse assessment required'}}</h3><p>Department: {{p.department}}</p><p>Flags: {{p.flags|join(', ') or 'None detected'}}</p><p>Reasons: {{p.reasons|join('; ')}}</p><a href="/">Return to queue</a></div>"""
        return render_template_string(PAGE,body=render_template_string(body,p=p,visit=visit))
    body="""<div class=card><h2>New patient intake</h2><form method=post><div class=grid>{% for key,label in fields %}<div><label>{{label}}</label><input name={{key}} {% if key=='age_years' %}type=number min=0 max=120 required{% endif %}></div>{% endfor %}</div><p><label>Chief complaint</label><textarea name=chief_complaint></textarea></p><div class=grid><div><label>Known conditions</label><input name=known_conditions></div><div><label>Current medications</label><input name=current_medications></div></div><button class=primary>Record intake</button></form></div>"""
    fields=[('name','Patient name / alias'),('age_years','Age in years'),('sex','Sex'),('pregnant','Pregnant? Y/N'),('arrival_mode','Arrival mode'),('bp_systolic','Systolic BP'),('bp_diastolic','Diastolic BP'),('pulse_bpm','Pulse'),('temp_c','Temperature °C'),('spo2_pct','SpO₂ %')]
    return render_template_string(PAGE,body=render_template_string(body,fields=fields))

@app.post('/patient/<int:pid>/status')
def update_status(pid):
    status=request.form.get('status','Waiting')
    if status not in ['Waiting','In consultation','Discharged']: status='Waiting'
    with connect() as c:c.execute('UPDATE patients SET status=? WHERE id=?',(status,pid))
    return redirect(url_for('dashboard'))

@app.get('/analytics')
def analytics():
    with connect() as c:
        by_level=c.execute('SELECT COALESCE(level,0) level,COUNT(*) n FROM patients GROUP BY level ORDER BY level').fetchall()
        by_dep=c.execute('SELECT department,COUNT(*) n FROM patients GROUP BY department ORDER BY n DESC').fetchall()
    body="""<div class=grid><div class=card><h2>Visits by suggested level</h2>{% for x in levels %}<p>Level {{x.level or 'Review'}}: <b>{{x.n}}</b></p>{% else %}<p>No data yet.</p>{% endfor %}</div><div class=card><h2>Visits by department</h2>{% for x in deps %}<p>{{x.department}}: <b>{{x.n}}</b></p>{% else %}<p>No data yet.</p>{% endfor %}</div></div>"""
    return render_template_string(PAGE,body=render_template_string(body,levels=by_level,deps=by_dep))

@app.get('/api/health')
def health():
    loaded=get_bundle() is not None
    return jsonify(status='ok' if loaded else 'degraded',model_loaded=loaded,clinical_use=False,mode='ml_plus_rules' if loaded else 'rules_fallback')

@app.after_request
def headers(response):
    response.headers.setdefault('X-Content-Type-Options','nosniff')
    response.headers.setdefault('X-Frame-Options','DENY')
    response.headers.setdefault('Referrer-Policy','no-referrer')
    response.headers.setdefault('Cache-Control','no-store')
    return response
