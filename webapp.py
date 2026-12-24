# FLEX SOLVER web app - generated from the supplied FLEX VIP bot source
import os, sys, uuid, time, sqlite3, threading, queue, secrets, logging
from datetime import datetime
from functools import wraps
from flask import Flask, request, session, redirect, url_for, render_template_string, jsonify, flash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
DB_PATH = os.path.join(BASE_DIR, 'web_users.sqlite3')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'flex01030')
SECRET_KEY = os.getenv('FLASK_SECRET_KEY') or secrets.token_hex(32)
TRANSFER_PHONE = '01030814309'
PACKAGES = {5:25, 10:40, 25:80, 35:100, 50:165}
SINGLE_PRICE = 15
FREE_QUEUE_OPEN_DEFAULT = True

app = Flask(__name__)
app.secret_key = SECRET_KEY
logging.basicConfig(level=logging.INFO)

# Load the supplied solver functions without starting Telegram polling.
import bot as solver
class WebBotAdapter:
    def edit_message_text(self, text, chat_id, message_id, **kwargs):
        update_job_status(chat_id, text)
    def send_message(self, chat_id, text, **kwargs):
        update_job_status(chat_id, text)
    def send_photo(self, *args, **kwargs):
        return None
solver.bot = WebBotAdapter()
solver.send_solve_channel_notice = lambda *a, **k: None

JOB_QUEUE = queue.PriorityQueue()
WORKER_STARTED = False
WORKER_LOCK = threading.Lock()

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users(uid TEXT PRIMARY KEY, created_at TEXT, remaining INTEGER DEFAULT 0, package_limit INTEGER DEFAULT 0, used_students TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS payment_requests(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, kind TEXT, package_count INTEGER, amount INTEGER, sender_phone TEXT, status TEXT DEFAULT 'pending', created_at TEXT, decided_at TEXT);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, student_id TEXT, platform TEXT, status TEXT, progress TEXT, created_at TEXT, finished_at TEXT, mode TEXT, UNIQUE(uid, student_id, status));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
'''
def conn():
    c=sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory=sqlite3.Row
    return c
with conn() as c:
    c.executescript(SCHEMA)
    c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('free_open',?)", ('1' if FREE_QUEUE_OPEN_DEFAULT else '0',))

def get_uid():
    if 'uid' not in session:
        session['uid'] = uuid.uuid4().hex
        with conn() as c: c.execute('INSERT OR IGNORE INTO users(uid,created_at) VALUES(?,?)',(session['uid'],datetime.utcnow().isoformat()))
    return session['uid']

def ensure_user(uid):
    with conn() as c: c.execute('INSERT OR IGNORE INTO users(uid,created_at) VALUES(?,?)',(uid,datetime.utcnow().isoformat()))

def update_job_status(uid_num, text):
    uid = app.config.get('NUM_TO_UID', {}).get(str(uid_num))
    if not uid: return
    with conn() as c:
        c.execute("UPDATE jobs SET progress=? WHERE uid=? AND status='running'", (str(text)[:5000],uid))

def free_open():
    with conn() as c:
        r=c.execute("SELECT value FROM settings WHERE key='free_open'").fetchone()
    return bool(r and r['value']=='1')

def user_info(uid):
    ensure_user(uid)
    with conn() as c:
        row=c.execute('SELECT * FROM users WHERE uid=?',(uid,)).fetchone()
        pending=c.execute("SELECT COUNT(*) n FROM payment_requests WHERE uid=? AND status='pending'",(uid,)).fetchone()['n']
        jobs=c.execute('SELECT * FROM jobs WHERE uid=? ORDER BY id DESC LIMIT 8',(uid,)).fetchall()
    return row,pending,jobs

INDEX = r'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FLEX SOLVER</title><style>
:root{--bg:#050812;--panel:#0d1322;--line:#252c40;--muted:#9ba6bc;--cyan:#27c7ed;--violet:#7867ff}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 80% 0%,#1a1740 0,transparent 40%),radial-gradient(ellipse at 0% 30%,#06283a 0,transparent 34%),var(--bg);color:#f6f7ff;font-family:Tahoma,Arial,sans-serif;min-height:100vh}header{height:74px;border-bottom:1px solid #22283a;display:flex;align-items:center;justify-content:space-between;padding:0 max(5%,calc((100% - 1180px)/2));position:sticky;top:0;background:#060914eF;backdrop-filter:blur(12px);z-index:5}.brand{font-size:22px;font-weight:900}.brand span{color:var(--cyan)}nav a{color:#b8c2d8;text-decoration:none;margin:0 12px;font-size:14px}.wrap{max-width:1180px;margin:auto;padding:55px 22px}.hero{display:grid;grid-template-columns:1fr .8fr;gap:38px;align-items:center;min-height:430px}.eyebrow{color:var(--cyan);font-size:12px;letter-spacing:2px;font-weight:bold}.hero h1{font-size:clamp(38px,6vw,68px);line-height:1.18;margin:18px 0}.gradient{background:linear-gradient(90deg,#8d72ff,#24c8ed);background-clip:text;color:transparent}.lead{color:#aeb8ca;line-height:2;max-width:600px}.panel{background:linear-gradient(145deg,#14182aee,#0b101c);border:1px solid var(--line);border-radius:22px;padding:25px;box-shadow:0 20px 60px #0005}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:20px}.stat{background:#ffffff08;border:1px solid #ffffff10;border-radius:14px;padding:15px;text-align:center}.stat b{font-size:26px}.stat small{display:block;color:var(--muted);margin-top:6px}.btn{border:0;border-radius:12px;padding:14px 20px;background:linear-gradient(100deg,var(--violet),var(--cyan));color:white;font-weight:bold;cursor:pointer;text-decoration:none;display:inline-block}.btn.secondary{background:#111827;border:1px solid #343c55}.btn:disabled{opacity:.45;cursor:not-allowed}.actions{display:flex;gap:12px;flex-wrap:wrap;margin:25px 0}.section{padding:35px 0}.section h2{font-size:30px}.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}.package{border:1px solid var(--line);background:#090e19;border-radius:16px;padding:22px;cursor:pointer;text-align:right;color:white}.package:hover,.package.selected{border-color:#8d72ff;background:#17152d}.package strong{font-size:28px}.package .price{color:#fff;font-size:22px;font-weight:bold;margin-top:14px}.field{width:100%;padding:14px;border-radius:12px;border:1px solid #343d55;background:#070c16;color:white;margin:8px 0 16px;outline:none}.field:focus{border-color:var(--violet)}label{display:block;color:#d9def0;font-size:14px}.hidden{display:none}.notice{padding:14px;border:1px solid #284c60;background:#102535;border-radius:12px;color:#9ceaff;margin:15px 0}.history{border:1px solid var(--line);border-radius:14px;padding:14px;margin:9px 0;background:#090e19}.footer{border-top:1px solid var(--line);padding:30px;text-align:center;color:var(--muted)}.row{display:flex;justify-content:space-between;gap:15px;align-items:center}.pill{padding:5px 10px;border-radius:20px;background:#211e42;color:#b5aaff;font-size:12px}@media(max-width:760px){.hero{grid-template-columns:1fr}.wrap{padding:30px 16px}header{padding:0 16px}nav a{margin:0 4px;font-size:12px}.stats{grid-template-columns:repeat(3,1fr)}}
</style></head><body><header><div class="brand">FLEX <span>SOLVER</span></div><nav><a href="#solve">الحل</a><a href="#vip">باقات VIP</a><a href="https://t.me/flexsolver" target="_blank">Telegram</a><a href="/admin">الإدارة</a></nav></header><main class="wrap">{% with messages=get_flashed_messages() %}{% for message in messages %}<div class="notice">{{message}}</div>{% endfor %}{% endwith %}<section class="hero"><div><div class="eyebrow">FLEX SOLVER • SMART LEARNING</div><h1>اختارها. حلّها.<br><span class="gradient">وتقدم للأمام.</span></h1><p class="lead">حل المنهج خطوة بخطوة، مع طابور مجاني ونظام VIP فوري. تابع حالة طلبك من نفس الصفحة.</p><div class="actions"><a class="btn" href="#solve">ابدأ الحل المجاني</a><a class="btn secondary" href="#vip">الحل السريع ⚡ 15 ج</a></div><div class="muted">● {{'الحل المجاني مفتوح' if free else 'الحل المجاني مغلق حالياً'}}　•　طابور منظم　•　متابعة مباشرة</div></div><div class="panel"><div class="row"><b>إزاي تشتغل؟</b><span class="pill">مباشر</span></div><div class="stats"><div class="stat"><b>100%</b><small>متابعة الطلب</small></div><div class="stat"><b>VIP</b><small>حل مباشر</small></div><div class="stat"><b>24/7</b><small>طلبات أونلاين</small></div></div><p class="muted">1. اختار نوع الحل والسنة/المادة.</p><p class="muted">2. اكتب كود الطالب وكلمة السر.</p><p class="muted">3. تابع التقدم والنتيجة من حسابك.</p></div></section>
<section id="solve" class="section"><h2>ابدأ حل جديد</h2><div class="panel"><div class="actions"><button class="btn" type="button" onclick="mode('free')">الحل المجاني</button><button class="btn secondary" type="button" onclick="mode('single')">VIP حل واحد • 15 جنيه</button></div><div id="freebox" class="{{'hidden' if not free else ''}}">{% if not free %}<div class="notice">الحل المجاني مغلق من الإدارة حالياً.</div>{% else %}<div class="notice">طلبك هيدخل طابور الانتظار المجاني.</div>{% endif %}</div><form method="post" action="/solve" id="solveform"><input type="hidden" name="mode" id="mode" value="free"><label>المنصة / المادة</label><select class="field" name="platform"><option value="js">JavaScript</option><option value="python">Python</option><option value="spx">الثقافة المالية</option></select><label>كود الطالب</label><input class="field" name="student_id" required autocomplete="off"><label>كلمة السر</label><input class="field" name="password" type="password" required autocomplete="off"><button class="btn" type="submit" {% if not free %}disabled{% endif %} id="solvebtn">إرسال طلب الحل</button></form></div></section>
<section id="vip" class="section"><h2>باقات VIP</h2><p class="muted">اختار الباقة المناسبة — كل طالب يقدر يحل الكورس كامل.</p><div class="grid">{% for count,price in packages.items() %}<button class="package" onclick="choosePack({{count}},{{price}})"><div class="muted">حساب VIP يحل</div><strong>{{count}}</strong> <span>طلاب</span><div class="price">{{price}} جنيه</div>{% if count==10 %}<span class="pill">عرض مميز</span>{% endif %}</button>{% endfor %}</div><div class="panel" style="margin-top:18px"><div class="row"><b id="paytitle">طلب VIP</b><span class="pill">Vodafone Cash</span></div><p class="muted">حوّل على الرقم التالي ثم اكتب رقم الموبايل اللي حولت منه.</p><h2 style="color:#48d8ef;direction:ltr;text-align:right">{{phone}}</h2><form method="post" action="/payment"><input type="hidden" name="kind" id="paykind" value="single"><input type="hidden" name="package_count" id="packcount" value="1"><label>رقم الموبايل اللي حولت منه</label><input class="field" name="sender_phone" required inputmode="tel" pattern="[0-9+ ]{8,16}"><button class="btn" type="submit" id="paybtn">إنشاء طلب — 15 جنيه</button></form></div></section>
<section class="section"><h2>طلباتك الأخيرة</h2><p class="muted">رصيد الحلول المتبقية: <b>{{remaining}}</b> — طلبات الدفع المعلقة: {{pending}}</p>{% for j in jobs %}<div class="history"><div class="row"><b>{{j['student_id']}}</b><span class="pill">{{j['status']}}</span></div><small class="muted">{{j['progress'] or 'في انتظار التحديث'}}</small></div>{% else %}<p class="muted">لسه مفيش طلبات.</p>{% endfor %}</section></main><footer class="footer">FLEX SOLVER • <a href="https://t.me/flexsolver" style="color:#39c9ed">جروب تيليجرام</a></footer><script>
function mode(m){document.getElementById('mode').value=m;document.getElementById('solvebtn').textContent=m==='free'?'إرسال للطابور المجاني':'طلب حل VIP';document.getElementById('solvebtn').disabled=(m==='free' && {{'true' if not free else 'false'}});document.getElementById('freebox').classList.toggle('hidden',m!=='free');}
function choosePack(n,p){document.getElementById('paykind').value='package';document.getElementById('packcount').value=n;document.getElementById('paytitle').textContent='باقة '+n+' طلاب';document.getElementById('paybtn').textContent='إنشاء طلب — '+p+' جنيه';document.getElementById('paybtn').scrollIntoView({behavior:'smooth',block:'center'});}
</script></body></html>'''

ADMIN = r'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FLEX Admin</title><style>body{background:#080b15;color:#fff;font-family:Tahoma;padding:25px;max-width:1100px;margin:auto}.box{background:#12182a;border:1px solid #30384d;border-radius:16px;padding:20px;margin:14px 0}input,button{padding:12px;border-radius:9px;border:1px solid #39445e;background:#090e1a;color:white;margin:5px}button{cursor:pointer;background:#6457dc}.row{display:flex;justify-content:space-between;gap:15px;flex-wrap:wrap}.muted{color:#aab4c9}a{color:#4ad5f1}</style></head><body><h1>لوحة تحكم FLEX</h1><p><a href="/">العودة للموقع</a></p>{% if not logged %}<div class="box"><h3>دخول الأدمن</h3><form method="post"><input type="password" name="password" placeholder="كلمة مرور الأدمن" required><button>دخول</button></form></div>{% else %}<div class="box"><div class="row"><h3>الحل المجاني: {{'مفتوح' if free else 'مغلق'}}</h3><form method="post" action="/admin/toggle"><button>{{'غلق الحل المجاني' if free else 'فتح الحل المجاني'}}</button></form></div><p class="muted">طلبات الحل المجاني والطابور يتم تشغيلها تلقائياً بالترتيب.</p></div><h2>طلبات الدفع المعلقة</h2>{% for r in requests %}<div class="box"><div class="row"><div><b>#{{r['id']}} — {{'حل واحد' if r['kind']=='single' else 'باقة '+(r['package_count']|string)+' طالب'}}</b><p>المبلغ: {{r['amount']}} جنيه</p><p>رقم المحوّل: {{r['sender_phone']}}</p><small class="muted">UID: {{r['uid']}} | {{r['created_at']}}</small></div><div><form method="post" action="/admin/decision"><input type="hidden" name="id" value="{{r['id']}}"><button name="decision" value="approve">قبول</button><button name="decision" value="reject">رفض</button></form></div></div></div>{% else %}<p class="muted">لا توجد طلبات معلقة.</p>{% endfor %}<h2>آخر طلبات الحل</h2>{% for j in jobs %}<div class="box"><b>{{j['student_id']}}</b> — {{j['status']}}<p class="muted">{{j['progress'] or ''}}</p></div>{% endfor %}<form method="post" action="/admin/logout"><button>تسجيل خروج</button></form>{% endif %}</body></html>'''

@app.get('/')
def home():
    uid=get_uid(); row,pending,jobs=user_info(uid)
    return render_template_string(INDEX,free=free_open(),packages=PACKAGES,phone=TRANSFER_PHONE,remaining=row['remaining'],pending=pending,jobs=jobs)

@app.post('/payment')
def payment():
    uid=get_uid(); kind=request.form.get('kind','single'); count=1
    if kind=='package':
        try: count=int(request.form.get('package_count','0'))
        except: count=0
        if count not in PACKAGES: return 'باقة غير صالحة',400
        amount=PACKAGES[count]
    else: kind='single'; amount=SINGLE_PRICE
    phone=''.join(ch for ch in request.form.get('sender_phone','') if ch.isdigit() or ch=='+')
    if len(phone)<8 or len(phone)>16: return 'رقم التحويل غير صحيح',400
    with conn() as c:
        c.execute('INSERT INTO payment_requests(uid,kind,package_count,amount,sender_phone,created_at) VALUES(?,?,?,?,?,?)',(uid,kind,count,amount,phone,datetime.utcnow().isoformat()))
    flash('تم إنشاء طلب الدفع، وهيظهر للأدمن للمراجعة.')
    return redirect(url_for('home'))

@app.post('/solve')
def solve():
    uid=get_uid(); mode=request.form.get('mode','free'); platform=request.form.get('platform'); student=request.form.get('student_id','').strip(); password=request.form.get('password','')
    if platform not in ('js','python','spx') or not student or not password: return 'بيانات ناقصة أو غير صحيحة',400
    with conn() as c:
        row=c.execute('SELECT * FROM users WHERE uid=?',(uid,)).fetchone()
        if mode=='free' and not free_open(): return 'الحل المجاني مغلق حالياً',403
        if mode=='single' and row['remaining']<1: return 'لا يوجد رصيد VIP. اطلب حل واحد أو باقة أولاً.',403
        used=set(filter(None,(row['used_students'] or '').split('|')))
        if mode=='single' and student in used: return 'هذا الطالب تم استخدامه من قبل في الباقة الحالية.',409
        exists=c.execute("SELECT id FROM jobs WHERE uid=? AND status IN ('queued','running')",(uid,)).fetchone()
        if exists: return 'لديك طلب حل قيد الانتظار بالفعل. انتظر انتهاءه أولاً.',409
        cur=c.execute("INSERT INTO jobs(uid,student_id,platform,status,progress,created_at,mode) VALUES(?,?,?,'queued',?,?,?)",(uid,student,platform,'طلبك في الطابور',datetime.utcnow().isoformat(),mode))
        job_id=cur.lastrowid
    JOB_QUEUE.put((0 if mode=='single' else 1, job_id,uid,student,password,platform,mode))
    return redirect(url_for('home'))

@app.get('/status/<int:job_id>')
def status(job_id):
    uid=get_uid()
    with conn() as c: r=c.execute('SELECT status,progress FROM jobs WHERE id=? AND uid=?',(job_id,uid)).fetchone()
    if not r:return jsonify({'error':'not found'}),404
    return jsonify(dict(r))

@app.route('/admin',methods=['GET','POST'])
def admin():
    if request.method=='POST' and 'password' in request.form:
        if secrets.compare_digest(request.form.get('password',''),ADMIN_PASSWORD): session['admin']=True
        else: flash('كلمة المرور غير صحيحة')
        return redirect('/admin')
    logged=bool(session.get('admin'))
    with conn() as c:
        reqs=c.execute("SELECT * FROM payment_requests WHERE status='pending' ORDER BY id DESC").fetchall() if logged else []
        jobs=c.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 30').fetchall() if logged else []
    return render_template_string(ADMIN,logged=logged,free=free_open(),requests=reqs,jobs=jobs)

@app.post('/admin/toggle')
def toggle():
    if not session.get('admin'): return redirect('/admin')
    with conn() as c: c.execute("UPDATE settings SET value=? WHERE key='free_open'",('0' if free_open() else '1',))
    return redirect('/admin')

@app.post('/admin/decision')
def decision():
    if not session.get('admin'): return redirect('/admin')
    rid=request.form.get('id'); decision=request.form.get('decision')
    with conn() as c:
        r=c.execute("SELECT * FROM payment_requests WHERE id=? AND status='pending'",(rid,)).fetchone()
        if not r:return redirect('/admin')
        if decision=='approve':
            grant=1 if r['kind']=='single' else int(r['package_count'])
            c.execute('UPDATE users SET remaining=remaining+?, package_limit=package_limit+? WHERE uid=?',(grant,grant,r['uid']))
            c.execute("UPDATE payment_requests SET status='approved',decided_at=? WHERE id=?",(datetime.utcnow().isoformat(),rid))
        else:c.execute("UPDATE payment_requests SET status='rejected',decided_at=? WHERE id=?",(datetime.utcnow().isoformat(),rid))
    return redirect('/admin')

@app.post('/admin/logout')
def admin_logout(): session.pop('admin',None); return redirect('/admin')

# One worker serializes free/VIP jobs. The exact supplied solver functions are reused.
def worker():
    while True:
        priority,job_id,uid,student,password,platform,mode=JOB_QUEUE.get()
        uid_num=int(uid[:14],16)
        app.config.setdefault('NUM_TO_UID',{})[str(uid_num)]=uid
        try:
            with conn() as c:c.execute("UPDATE jobs SET status='running',progress='بدأ تسجيل الدخول...',finished_at=NULL WHERE id=?",(job_id,))
            solver.USERS[uid_num]={'running':True,'queued':False,'vip_unlocked':False}
            solver.DB.setdefault('credits',{})[str(uid_num)]='max'
            solver.save_db(solver.DB)
            if platform=='js': solver.run_qureo_tool(uid_num,job_id,student,password,'javascript_ar','javascript_final_db.json','JavaScript')
            elif platform=='python': solver.run_qureo_tool(uid_num,job_id,student,password,'python_short_ar','max.json','Python')
            else: solver.run_spx_tool(uid_num,job_id,student,password)
            status_text='تم التنفيذ'
            with conn() as c:
                current=c.execute('SELECT progress FROM jobs WHERE id=?',(job_id,)).fetchone()
                p=current['progress'] if current else ''
                success=('تم حل المنهج بالكامل' in (p or '') or 'تم إنهاء الثقافة المالية' in (p or ''))
                if success:
                    c.execute("UPDATE jobs SET status='completed',finished_at=? WHERE id=?",(datetime.utcnow().isoformat(),job_id))
                    if mode=='single':
                        row=c.execute('SELECT remaining,used_students FROM users WHERE uid=?',(uid,)).fetchone()
                        used=set(filter(None,(row['used_students'] or '').split('|'))); used.add(student)
                        c.execute('UPDATE users SET remaining=MAX(remaining-1,0),used_students=? WHERE uid=?',('|'.join(sorted(used)),uid))
                else:
                    c.execute("UPDATE jobs SET status='failed',finished_at=? WHERE id=?",(datetime.utcnow().isoformat(),job_id))
            solver.USERS[uid_num]['running']=False
        except Exception as e:
            logging.exception('solve job failed')
            with conn() as c:c.execute("UPDATE jobs SET status='failed',progress=?,finished_at=? WHERE id=?",(str(e)[:1000],datetime.utcnow().isoformat(),job_id))
        finally:
            JOB_QUEUE.task_done()

@app.before_request
def start_worker():
    global WORKER_STARTED
    with WORKER_LOCK:
        if not WORKER_STARTED:
            threading.Thread(target=worker,daemon=True).start(); WORKER_STARTED=True

if __name__=='__main__':
    app.run(host='0.0.0.0',port=int(os.getenv('PORT','5000')),debug=False)
