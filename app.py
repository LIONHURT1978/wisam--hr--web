from flask import Flask, request, jsonify, session, redirect, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
import sqlite3, os, sys
BASE=Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
 DATA_DIR=Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "WISAM HR" / "data"
else:
 DATA_DIR=BASE/"data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB=DATA_DIR/"wisam_hr.sqlite3"
app=Flask(__name__)
_secret=os.environ.get("WISAM_SECRET_KEY")
if not _secret:
 _key_file=DATA_DIR/"session.key"
 if not _key_file.exists():
  _key_file.write_text(os.urandom(48).hex(),encoding="utf-8")
 try: os.chmod(_key_file,0o600)
 except OSError: pass
 _secret=_key_file.read_text(encoding="utf-8").strip()
app.secret_key=_secret

def connect():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
 c.execute("PRAGMA foreign_keys=ON")
 return c

@app.before_request
def enforce_api_permissions():
 if not request.path.startswith("/api/"):
  return None
 if not session.get("user"):
  return jsonify(error="غير مصرح"),401
 role=session.get("role","hr")
 if role=="viewer" and request.method not in ("GET","HEAD","OPTIONS"):
  return jsonify(error="حساب المشاهدة لا يملك صلاحية التعديل"),403
 if role=="hr" and request.path.startswith("/api/users"):
  return jsonify(error="إدارة المستخدمين متاحة للمدير فقط"),403
 if role not in ("admin","hr","viewer"):
  return jsonify(error="صلاحية الحساب غير معروفة"),403
 return None
with connect() as c:
 c.executescript("""
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS departments(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL);
 CREATE TABLE IF NOT EXISTS employees(id INTEGER PRIMARY KEY,employee_no TEXT UNIQUE NOT NULL,full_name TEXT NOT NULL,phone TEXT,email TEXT,department_id INTEGER,job_title TEXT,hire_date TEXT,status TEXT DEFAULT 'على رأس العمل',salary REAL DEFAULT 0,FOREIGN KEY(department_id) REFERENCES departments(id));
 CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY,employee_id INTEGER,work_date TEXT,check_in TEXT,check_out TEXT,status TEXT,UNIQUE(employee_id,work_date));
 CREATE TABLE IF NOT EXISTS leaves(id INTEGER PRIMARY KEY,employee_id INTEGER,leave_type TEXT,start_date TEXT,end_date TEXT,days INTEGER,status TEXT DEFAULT 'قيد المراجعة');
 """)
 if not c.execute("SELECT 1 FROM users").fetchone(): c.execute("INSERT INTO users(username,password) VALUES(?,?)",("admin",generate_password_hash("admin")))
 if not c.execute("SELECT 1 FROM departments").fetchone(): c.executemany("INSERT OR IGNORE INTO departments(name) VALUES(?)",[("الإدارة",),("الموارد البشرية",),("الحسابات",),("تقنية المعلومات",)])
def auth(): return bool(session.get("user"))
HTML="""<!doctype html><html lang='ar' dir='rtl'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>WISAM HR MANAGEMENT</title>
<style>@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');*{box-sizing:border-box}body{margin:0;background:#f3f6fb;color:#19263d;font-family:Cairo,Arial}.layout{display:flex;min-height:100vh}.side{width:235px;background:#14213b;color:white;padding:22px}.side h2{font-size:20px}.side button{display:block;width:100%;text-align:right;background:transparent;color:#d8e0ef;margin:4px 0}.main{padding:28px;flex:1;min-width:0}button{border:0;border-radius:9px;padding:10px 15px;background:#315bea;color:white;font:inherit;cursor:pointer}.panel,.card{background:white;border:1px solid #e4eaf2;border-radius:15px;padding:18px;margin:12px 0}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.num{font-size:28px;font-weight:bold}input,select{padding:10px;border:1px solid #dce3ed;border-radius:8px;margin:5px;width:100%;font:inherit}table{border-collapse:collapse;width:100%;background:white}td,th{text-align:right;padding:10px;border-bottom:1px solid #e8edf3}.muted{color:#78869b;font-size:13px}.form{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.portrait{width:125px;height:125px;border-radius:50%;object-fit:cover;border:4px solid #edf1ff}@media(max-width:750px){.layout{display:block}.side{width:100%}.side button{display:inline-block;width:auto}.cards{grid-template-columns:repeat(2,1fr)}.form{grid-template-columns:1fr}.main{padding:14px}}</style>
<body>{% if not logged %}<div class='panel' style='max-width:390px;margin:10vh auto;padding:28px'><h2>WISAM HR MANAGEMENT</h2><p>نظام وسام لإدارة الموارد البشرية</p><form id='login'><input name='username' value='admin' placeholder='اسم المستخدم'><input name='password' type='password' value='admin' placeholder='كلمة المرور'><button>تسجيل الدخول</button></form><p class='muted'>الدخول الأولي: admin / admin — غيّر كلمة المرور قبل الاستخدام الفعلي.</p><div id='error'></div></div><script>document.querySelector('#login').onsubmit=async e=>{e.preventDefault();let r=await fetch('/login',{method:'POST',body:new FormData(e.target)});if(r.ok)location.href='/';else document.querySelector('#error').textContent='بيانات الدخول غير صحيحة'}</script>
{% else %}<div class='layout'><aside class='side'><h2>WISAM HR</h2><p class='muted'>HUMAN RESOURCES</p><button type="button" data-hr-page="dashboard" onclick="window.navigateHRPage('dashboard')">لوحة التحكم</button><button type="button" data-hr-page="employees" onclick="window.navigateHRPage('employees')">الموظفون</button><button type="button" data-hr-page="departments" onclick="window.navigateHRPage('departments')">الأقسام</button><button type="button" data-hr-page="attendance" onclick="window.navigateHRPage('attendance')">الحضور والانصراف</button><button type="button" data-hr-page="leaves" onclick="window.navigateHRPage('leaves')">الإجازات</button><button type="button" data-hr-page="payroll" onclick="window.navigateHRPage('payroll')">الرواتب</button><button type="button" data-hr-page="reports" onclick="window.navigateHRPage('reports')">التقارير والنسخ الاحتياطي</button><button type="button" data-hr-page="about" onclick="window.navigateHRPage('about')">عن البرنامج</button><button onclick='fetch("/logout",{method:"POST"}).then(()=>location.href="/login")'>تسجيل الخروج</button></aside><main class='main'><h1 id='heading'>لوحة التحكم</h1><div class='muted'>نظام موارد بشرية محلي — قاعدة البيانات محفوظة على هذا الحاسوب</div><section id='view'></section></main></div>
<script>
async function req(u,o){let r=await fetch(u,{headers:{'Content-Type':'application/json'},...o});let j=await r.json();if(!r.ok)throw Error(j.error||'تعذر تنفيذ العملية');return j}
function table(head,rows){return '<div style="overflow:auto"><table><tr>'+head.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+(x||'')+'</td>').join('')+'</tr>').join('')+'</table></div>'}
function field(label,name,type){return '<label>'+label+'<input name="'+name+'" type="'+(type||'text')+'"></label>'}
async function navigateHRPage(p){let v=document.querySelector('#view'),h=document.querySelector('#heading');h.textContent=({dashboard:'لوحة التحكم',employees:'إدارة الموظفين',departments:'الأقسام',attendance:'الحضور والانصراف',leaves:'الإجازات',payroll:'الرواتب',career:'الترفيعات والعقوبات',service:'التقاعد وإنهاء الخدمة',documents:'مستندات الموظفين',users:'المستخدمون والصلاحيات',reports:'التقارير والنسخ الاحتياطي',about:'عن البرنامج'})[p];
if(p==='dashboard'){let d=await req('/api/dashboard');v.innerHTML='<div class="cards"><div class="card">إجمالي الموظفين<div class="num">'+d.total+'</div></div><div class="card">على رأس العمل<div class="num">'+d.active+'</div></div><div class="card">الأقسام<div class="num">'+d.departments+'</div></div><div class="card">طلبات الإجازة<div class="num">'+d.pending+'</div></div></div><div class="panel">مرحباً بك في نظام WISAM HR MANAGEMENT.</div>'}
if(p==='employees'){let a=await req('/api/employees');v.innerHTML='<div class="panel"><button onclick="addEmployee()">+ إضافة موظف</button> <a href="/api/export"><button>تصدير CSV</button></a><br><br>'+table(['الرقم','الاسم','القسم','الوظيفة','الهاتف','الحالة',''],a.map(x=>[x.employee_no,x.full_name,x.department,x.job_title,x.phone,x.status,'<button onclick="delEmployee('+x.id+')">حذف</button>']))+'</div>'}
if(p==='departments'){let a=await req('/api/departments');v.innerHTML='<div class="panel"><form id="dep">'+field('اسم القسم','name')+'<button>إضافة قسم</button></form><br>'+table(['الأقسام'],a.map(x=>[x.name]))+'</div>';document.querySelector('#dep').onsubmit=async e=>{e.preventDefault();await req('/api/departments',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage(p)}}
if(p==='attendance'){let [a,es]=await Promise.all([req('/api/attendance'),req('/api/employees')]);v.innerHTML='<div class="panel"><h3>تسجيل حضور أو انصراف</h3><form id="att" class="form"><label>الموظف<select name="employee_id" required>'+es.map(x=>'<option value="'+x.id+'">'+x.full_name+'</option>').join('')+'</select></label>'+field('التاريخ','work_date','date')+field('وقت الحضور','check_in','time')+field('وقت الانصراف','check_out','time')+'<label>الحالة<select name="status"><option>حاضر</option><option>متأخر</option><option>غائب</option><option>إجازة</option></select></label><button>حفظ سجل الدوام</button></form></div><div class="panel"><a href="/api/reports/attendance.csv"><button>تصدير سجل الحضور CSV</button></a><br><br>'+table(['الموظف','التاريخ','الحضور','الانصراف','الحالة'],a.map(x=>[x.full_name,x.work_date,x.check_in,x.check_out,x.status]))+'</div>';document.querySelector('#att').onsubmit=async e=>{e.preventDefault();try{await req('/api/attendance',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('attendance')}catch(x){alert(x.message)}}}
if(p==='leaves'){let [a,es]=await Promise.all([req('/api/leaves'),req('/api/employees')]);v.innerHTML='<div class="panel"><h3>إضافة طلب إجازة</h3><form id="leave" class="form"><label>الموظف<select name="employee_id" required>'+es.map(x=>'<option value="'+x.id+'">'+x.full_name+'</option>').join('')+'</select></label>'+field('نوع الإجازة','leave_type')+field('من تاريخ','start_date','date')+field('إلى تاريخ','end_date','date')+field('عدد الأيام','days','number')+'<button>حفظ الطلب</button></form></div><div class="panel">'+table(['الموظف','النوع','من','إلى','الأيام','الحالة'],a.map(x=>[x.full_name,x.leave_type,x.start_date,x.end_date,x.days,x.status]))+'</div>';document.querySelector('#leave').onsubmit=async e=>{e.preventDefault();try{await req('/api/leaves',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('leaves')}catch(x){alert(x.message)}}}
if(p==='payroll'){let [a,es]=await Promise.all([req('/api/payroll'),req('/api/employees')]);v.innerHTML='<div class="panel"><h3>إعداد كشف راتب شهري</h3><form id="pay" class="form"><label>الموظف<select name="employee_id" required>'+es.map(x=>'<option value="'+x.id+'">'+x.full_name+'</option>').join('')+'</select></label>'+field('الشهر (YYYY-MM)','pay_month')+field('الراتب الأساسي','basic_salary','number')+field('المخصصات','allowances','number')+field('الاستقطاعات','deductions','number')+field('تاريخ الدفع','paid_on','date')+'<label>الحالة<select name="status"><option>غير مدفوع</option><option>مدفوع</option></select></label><button>حفظ كشف الراتب</button></form><p class="muted">يحتسب النظام صافي الراتب تلقائياً.</p></div><div class="panel"><a href="/api/reports/payroll.csv"><button>تصدير الرواتب CSV</button></a><br><br>'+table(['رقم الموظف','الاسم','الشهر','الأساسي','المخصصات','الاستقطاعات','الصافي','الحالة'],a.map(x=>[x.employee_no,x.full_name,x.pay_month,x.basic_salary,x.allowances,x.deductions,x.net_salary,x.status]))+'</div>';document.querySelector('#pay').onsubmit=async e=>{e.preventDefault();try{let result=await req('/api/payroll',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});alert('تم حفظ كشف الراتب. صافي الراتب: '+result.net_salary);navigateHRPage('payroll')}catch(x){alert(x.message)}}}
if(p==='career'){let [a,d,es]=await Promise.all([req('/api/career-actions'),req('/api/disciplinary-actions'),req('/api/employees')]);let opts=es.map(x=>'<option value="'+x.id+'">'+x.full_name+'</option>').join('');v.innerHTML='<div class="panel"><h3>الترفيع أو التغيير الوظيفي</h3><form id="career" class="form"><label>الموظف<select name="employee_id" required>'+opts+'</select></label><label>نوع الإجراء<select name="action_type"><option>ترفيع</option><option>تغيير عنوان وظيفي</option><option>زيادة راتب</option><option>نقل</option></select></label>'+field('تاريخ القرار','action_date','date')+field('العنوان السابق','old_title')+field('العنوان الجديد','new_title')+field('الراتب السابق','old_salary','number')+field('الراتب الجديد','new_salary','number')+field('سبب القرار','reason')+'<button>حفظ القرار</button></form></div><div class="panel"><h3>إجراء انضباطي</h3><form id="discipline" class="form"><label>الموظف<select name="employee_id" required>'+opts+'</select></label><label>نوع الإجراء<select name="action_type"><option>تنبيه</option><option>إنذار</option><option>عقوبة</option><option>شكر وتقدير</option></select></label>'+field('تاريخ الإجراء','action_date','date')+field('التفاصيل','details')+field('القرار','decision')+'<button>حفظ الإجراء</button></form></div><div class="panel"><h3>سجل الترفيعات والتغييرات</h3>'+table(['الموظف','الإجراء','التاريخ','العنوان الجديد','الراتب الجديد','السبب'],a.map(x=>[x.full_name,x.action_type,x.action_date,x.new_title,x.new_salary,x.reason]))+'</div><div class="panel"><h3>سجل الإجراءات الانضباطية</h3>'+table(['الموظف','الإجراء','التاريخ','التفاصيل','القرار'],d.map(x=>[x.full_name,x.action_type,x.action_date,x.details,x.decision]))+'</div>';document.querySelector('#career').onsubmit=async e=>{e.preventDefault();try{await req('/api/career-actions',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('career')}catch(x){alert(x.message)}};document.querySelector('#discipline').onsubmit=async e=>{e.preventDefault();try{await req('/api/disciplinary-actions',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('career')}catch(x){alert(x.message)}}}
if(p==='service'){let [a,es]=await Promise.all([req('/api/service-events'),req('/api/employees')]);let opts=es.map(x=>'<option value="'+x.id+'">'+x.full_name+'</option>').join('');v.innerHTML='<div class="panel"><h3>تسجيل إجراء خدمة</h3><form id="service" class="form"><label>الموظف<select name="employee_id">'+opts+'</select></label><label>نوع الإجراء<select name="event_type"><option>إحالة إلى التقاعد</option><option>إنهاء خدمة</option><option>استقالة</option><option>نقل</option><option>وفاة</option><option>أخرى</option></select></label>'+field('تاريخ الإجراء','event_date','date')+field('رقم الأمر الإداري','reference_no')+field('التفاصيل','details')+'<button>حفظ الإجراء</button></form></div><div class="panel">'+table(['الموظف','نوع الإجراء','التاريخ','رقم الأمر','التفاصيل'],a.map(x=>[x.full_name,x.event_type,x.event_date,x.reference_no,x.details]))+'</div>';document.querySelector('#service').onsubmit=async e=>{e.preventDefault();try{await req('/api/service-events',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('service')}catch(x){alert(x.message)}}}
if(p==='documents'){let [a,es]=await Promise.all([req('/api/employee-documents'),req('/api/employees')]);let opts=es.map(x=>'<option value="'+x.id+'">'+x.full_name+'</option>').join('');v.innerHTML='<div class="panel"><h3>إضافة بيانات مستند موظف</h3><form id="doc" class="form"><label>الموظف<select name="employee_id">'+opts+'</select></label>'+field('نوع المستند','document_type')+field('اسم المستند / وصفه','document_name')+field('رقم المستند','reference_no')+field('تاريخ الإصدار','issue_date','date')+field('تاريخ الانتهاء','expiry_date','date')+field('ملاحظات','notes')+'<button>حفظ بيانات المستند</button></form><p class="muted">هذه النسخة تحفظ بيانات وفهرسة المستند فقط؛ رفع الملفات الفعلية يحتاج وحدة مرفقات آمنة لاحقاً.</p></div><div class="panel">'+table(['الموظف','النوع','المستند','الرقم','الإصدار','الانتهاء'],a.map(x=>[x.full_name,x.document_type,x.document_name,x.reference_no,x.issue_date,x.expiry_date]))+'</div>';document.querySelector('#doc').onsubmit=async e=>{e.preventDefault();try{await req('/api/employee-documents',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('documents')}catch(x){alert(x.message)}}}
if(p==='users'){try{let a=await req('/api/users');v.innerHTML='<div class="panel"><h3>إضافة مستخدم</h3><form id="user" class="form">'+field('اسم المستخدم','username')+field('كلمة المرور (10 أحرف على الأقل)','password','password')+'<label>الصلاحية<select name="role"><option value="hr">الموارد البشرية</option><option value="viewer">مشاهدة فقط</option><option value="admin">مدير النظام</option></select></label><button>إنشاء المستخدم</button></form></div><div class="panel">'+table(['اسم المستخدم','الصلاحية',''],a.map(x=>[x.username,x.role,'<button onclick="removeUser('+x.id+')">حذف</button>']))+'</div>';document.querySelector('#user').onsubmit=async e=>{e.preventDefault();try{await req('/api/users',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('users')}catch(x){alert(x.message)}}}catch(x){v.innerHTML='<div class="panel">'+x.message+'</div>'}}
if(p==='reports')v.innerHTML='<div class="panel"><h3>النسخ الاحتياطي والتقارير</h3><a href="/api/export"><button>تقرير الموظفين CSV</button></a> <a href="/api/reports/attendance.csv"><button>تقرير الحضور CSV</button></a> <a href="/api/reports/payroll.csv"><button>تقرير الرواتب CSV</button></a> <a href="/api/backup"><button>تنزيل نسخة قاعدة البيانات</button></a></div><div class="panel"><h3>تغيير كلمة المرور</h3><form id="pwd">'+field('كلمة المرور الحالية','current_password','password')+field('كلمة المرور الجديدة (10 أحرف على الأقل)','new_password','password')+'<button>تحديث كلمة المرور</button></form></div>';if(p==='reports'){document.querySelector('#pwd').onsubmit=async e=>{e.preventDefault();try{await req('/api/change-password',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});alert('تم تغيير كلمة المرور')}catch(x){alert(x.message)}}}
if(p==='about')v.innerHTML='<div class="panel" style="display:flex;gap:22px;align-items:center;flex-wrap:wrap"><img class="portrait" src="/static/developer-photo.jpg" onerror="this.style.display=&quot;none&quot;"><div><h2>وسام عبد الستار حسين</h2><p>المطور والمصمم</p><p>الهاتف: 07812636447</p><p>البريد: iipswisam@gmail.com</p><b>لمزيد من التطوير وإجراء تعديلات أو التخصيص، الاتصال عبر وسائل الاتصال المذكورة.</b></div></div>'
}
async function removeUser(id){if(confirm('هل تريد حذف هذا المستخدم؟')){try{await req('/api/users/'+id,{method:'DELETE'});navigateHRPage('users')}catch(x){alert(x.message)}}}
async function addEmployee(){let v=document.querySelector('#view');v.innerHTML='<div class="panel"><h3>إضافة موظف</h3><form id="emp" class="form">'+field('رقم الموظف','employee_no')+field('الاسم الكامل','full_name')+field('الهاتف','phone')+field('البريد الإلكتروني','email')+field('العنوان الوظيفي','job_title')+field('تاريخ التعيين','hire_date','date')+field('الراتب','salary','number')+'<label>القسم<select name="department_id"><option value="">بدون قسم</option></select></label><button>حفظ</button></form></div>';let d=await req('/api/departments');document.querySelector('[name=department_id]').innerHTML='<option value="">بدون قسم</option>'+d.map(x=>'<option value="'+x.id+'">'+x.name+'</option>').join('');document.querySelector('#emp').onsubmit=async e=>{e.preventDefault();try{await req('/api/employees',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});navigateHRPage('employees')}catch(x){alert(x.message)}}}
async function delEmployee(id){if(confirm('تأكيد حذف الموظف؟')){await req('/api/employees/'+id,{method:'DELETE'});navigateHRPage('employees')}}
// Display navigation/API errors inside the page instead of leaving a blank panel.
const originalNavigateHRPage = navigateHRPage;
window.navigateHRPage = async function(page) {
  const panel = document.querySelector('#view');
  try {
    await originalNavigateHRPage(page);
  } catch (error) {
    console.error('WISAM HR page load failed:', page, error);
    panel.innerHTML = '<div class="panel" style="border:1px solid #d9534f;color:#8b1e1e"><h3>تعذر فتح هذه الصفحة</h3><p></p><button onclick="navigateHRPage(\''+page+'\')">إعادة المحاولة</button></div>';
    panel.querySelector('p').textContent = error && error.message ? error.message : 'حدث خطأ غير معروف أثناء تحميل البيانات.';
  }
};
// Use explicit event listeners instead of inline HTML handlers for reliable
// navigation in both Edge WebView2 and regular browsers.
// Capture navigation clicks at document level. This also works when
// WebView2 re-creates or wraps elements after the initial page render.
document.addEventListener('click', function(event) {
  const button = event.target && event.target.closest
    ? event.target.closest('[data-hr-page]') : null;
  if (!button) return;
  event.preventDefault();
  event.stopPropagation();
  const page = button.getAttribute('data-hr-page');
  if (page && typeof window.navigateHRPage === 'function') {
    window.navigateHRPage(page);
  }
}, true);
// Expose a diagnostic marker and show dashboard through the same public entry.
window.WISAM_HR_NAV_READY = true;
window.navigateHRPage('dashboard');
</script>{% endif %}</body></html>"""
@app.route("/login",methods=["GET","POST"])
def login():
 if request.method=="GET": return render_template_string(HTML,logged=False)
 d=request.get_json(silent=True) or request.form
 with connect() as c:u=c.execute("SELECT * FROM users WHERE username=?",(d.get("username",""),)).fetchone()
 if u and check_password_hash(u["password"],d.get("password","")): session["user"]=u["username"]; session["role"]=u["role"]; return jsonify(ok=True)
 return jsonify(error="بيانات الدخول غير صحيحة"),401
@app.post("/logout")
def logout(): session.clear(); return jsonify(ok=True)
@app.get("/")
def home(): return render_template_string(HTML,logged=True) if auth() else redirect("/login")
@app.get("/api/dashboard")
def dashboard():
 if not auth(): return jsonify(error="غير مصرح"),401
 with connect() as c:
  return jsonify(total=c.execute("SELECT COUNT(*) FROM employees").fetchone()[0],active=c.execute("SELECT COUNT(*) FROM employees WHERE status='على رأس العمل'").fetchone()[0],departments=c.execute("SELECT COUNT(*) FROM departments").fetchone()[0],pending=c.execute("SELECT COUNT(*) FROM leaves WHERE status='قيد المراجعة'").fetchone()[0])
@app.route("/api/employees",methods=["GET","POST"])
def employees():
 if not auth(): return jsonify(error="غير مصرح"),401
 with connect() as c:
  if request.method=="GET": return jsonify([dict(x) for x in c.execute("SELECT e.*,d.name department FROM employees e LEFT JOIN departments d ON d.id=e.department_id ORDER BY e.id DESC")])
  x=request.get_json()
  try:
   c.execute("INSERT INTO employees(employee_no,full_name,phone,email,department_id,job_title,hire_date,salary) VALUES(?,?,?,?,?,?,?,?)",(x["employee_no"],x["full_name"],x.get("phone"),x.get("email"),x.get("department_id") or None,x.get("job_title"),x.get("hire_date"),float(x.get("salary") or 0)))
   return jsonify(ok=True),201
  except sqlite3.IntegrityError: return jsonify(error="رقم الموظف مكرر أو البيانات غير مكتملة"),400
@app.delete("/api/employees/<int:i>")
def del_emp(i):
 if not auth(): return jsonify(error="غير مصرح"),401
 with connect() as c:c.execute("DELETE FROM employees WHERE id=?",(i,))
 return jsonify(ok=True)
@app.route("/api/departments",methods=["GET","POST"])
def departments():
 if not auth(): return jsonify(error="غير مصرح"),401
 with connect() as c:
  if request.method=="GET": return jsonify([dict(x) for x in c.execute("SELECT * FROM departments ORDER BY name")])
  try:c.execute("INSERT INTO departments(name) VALUES(?)",(request.json["name"],));return jsonify(ok=True)
  except sqlite3.IntegrityError:return jsonify(error="القسم موجود مسبقاً"),400
@app.get("/api/attendance")
def attendance():
 if not auth():return jsonify(error="غير مصرح"),401
 with connect() as c:return jsonify([dict(x) for x in c.execute("SELECT a.*,e.full_name FROM attendance a JOIN employees e ON e.id=a.employee_id ORDER BY work_date DESC")])
@app.get("/api/leaves")
def leaves():
 if not auth():return jsonify(error="غير مصرح"),401
 with connect() as c:return jsonify([dict(x) for x in c.execute("SELECT l.*,e.full_name FROM leaves l JOIN employees e ON e.id=l.employee_id ORDER BY l.id DESC")])
@app.get("/api/export")
def export():
 if not auth():return "غير مصرح",401
 import csv,io
 from flask import Response
 with connect() as c: rows=c.execute("SELECT employee_no,full_name,phone,email,job_title,hire_date,status,salary FROM employees").fetchall()
 s=io.StringIO();w=csv.writer(s);w.writerow(["رقم الموظف","الاسم","الهاتف","البريد","الوظيفة","تاريخ التعيين","الحالة","الراتب"]);w.writerows([tuple(x) for x in rows])
 return Response("\ufeff"+s.getvalue(),mimetype="text/csv",headers={"Content-Disposition":"attachment; filename=employees.csv"})
@app.get("/api/backup")
def backup():
 if not auth():return "غير مصرح",401
 from flask import send_file
 return send_file(DB,as_attachment=True,download_name="wisam_hr_backup.sqlite3")
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
