from flask import request, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
import sqlite3
from app import app, connect, auth, DB

# Additional local HR modules. All records remain in the local SQLite database.
with connect() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS payroll(
      id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL, pay_month TEXT NOT NULL,
      basic_salary REAL NOT NULL DEFAULT 0, allowances REAL NOT NULL DEFAULT 0,
      deductions REAL NOT NULL DEFAULT 0, net_salary REAL NOT NULL DEFAULT 0,
      paid_on TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'غير مدفوع',
      notes TEXT DEFAULT '', UNIQUE(employee_id,pay_month),
      FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS audit_log(
      id INTEGER PRIMARY KEY, username TEXT, action TEXT NOT NULL,
      details TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

def log(action, details=""):
    with connect() as c:
        c.execute("INSERT INTO audit_log(username,action,details) VALUES(?,?,?)",
                  (request.cookies.get("session",""), action, str(details)))

@app.route("/api/attendance", methods=["POST"])
def create_attendance():
    if not auth(): return jsonify(error="غير مصرح"), 401
    x=request.get_json(silent=True) or {}
    required=("employee_id","work_date")
    if any(not x.get(k) for k in required): return jsonify(error="الموظف والتاريخ مطلوبان"),400
    try:
        with connect() as c:
            c.execute("""INSERT INTO attendance(employee_id,work_date,check_in,check_out,status)
              VALUES(?,?,?,?,?) ON CONFLICT(employee_id,work_date) DO UPDATE SET
              check_in=excluded.check_in,check_out=excluded.check_out,status=excluded.status""",
              (int(x["employee_id"]),x["work_date"],x.get("check_in",""),x.get("check_out",""),x.get("status","حاضر")))
        return jsonify(ok=True)
    except sqlite3.IntegrityError: return jsonify(error="الموظف غير موجود أو البيانات غير صحيحة"),400

@app.route("/api/leaves", methods=["POST"])
def create_leave():
    if not auth(): return jsonify(error="غير مصرح"),401
    x=request.get_json(silent=True) or {}
    required=("employee_id","leave_type","start_date","end_date")
    if any(not x.get(k) for k in required): return jsonify(error="يرجى إكمال بيانات الإجازة"),400
    try:
        with connect() as c:
            c.execute("""INSERT INTO leaves(employee_id,leave_type,start_date,end_date,days,status)
              VALUES(?,?,?,?,?,?)""",(int(x["employee_id"]),x["leave_type"],x["start_date"],x["end_date"],
              max(1,int(x.get("days",1))),x.get("status","قيد المراجعة")))
        return jsonify(ok=True),201
    except (sqlite3.IntegrityError,ValueError): return jsonify(error="تعذر حفظ طلب الإجازة؛ تحقق من الموظف والبيانات"),400

@app.route("/api/payroll", methods=["GET","POST"])
def payroll():
    if not auth(): return jsonify(error="غير مصرح"),401
    with connect() as c:
        if request.method=="GET":
            rows=c.execute("""SELECT p.*,e.employee_no,e.full_name FROM payroll p
              JOIN employees e ON e.id=p.employee_id ORDER BY p.pay_month DESC,e.full_name""").fetchall()
            return jsonify([dict(r) for r in rows])
        x=request.get_json(silent=True) or {}
        try:
            basic=float(x.get("basic_salary",0)); allowances=float(x.get("allowances",0)); deductions=float(x.get("deductions",0))
            if basic<0 or allowances<0 or deductions<0 or deductions>basic+allowances:
                return jsonify(error="تحقق من مبالغ الراتب والاستحقاقات والاستقطاعات"),400
            net=basic+allowances-deductions
            c.execute("""INSERT INTO payroll(employee_id,pay_month,basic_salary,allowances,deductions,net_salary,paid_on,status,notes)
              VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(employee_id,pay_month) DO UPDATE SET
              basic_salary=excluded.basic_salary,allowances=excluded.allowances,deductions=excluded.deductions,
              net_salary=excluded.net_salary,paid_on=excluded.paid_on,status=excluded.status,notes=excluded.notes""",
              (int(x["employee_id"]),x["pay_month"],basic,allowances,deductions,net,x.get("paid_on",""),x.get("status","غير مدفوع"),x.get("notes","")))
            return jsonify(ok=True,net_salary=net),201
        except (KeyError,ValueError,sqlite3.IntegrityError):
            return jsonify(error="تعذر حفظ الراتب؛ تحقق من الموظف والشهر والمبالغ"),400

@app.post("/api/change-password")
def change_password():
    if not auth(): return jsonify(error="غير مصرح"),401
    x=request.get_json(silent=True) or {}
    if len(x.get("new_password",""))<10: return jsonify(error="كلمة المرور الجديدة يجب ألا تقل عن 10 أحرف"),400
    with connect() as c:
        user=c.execute("SELECT * FROM users WHERE username=?",(request_user(),)).fetchone()
        if not user or not check_password_hash(user["password"],x.get("current_password","")):
            return jsonify(error="كلمة المرور الحالية غير صحيحة"),400
        c.execute("UPDATE users SET password=? WHERE username=?",(generate_password_hash(x["new_password"]),user["username"]))
    return jsonify(ok=True)

def request_user():
    from flask import session
    return session.get("user","")


with connect() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS career_actions(
      id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL, action_type TEXT NOT NULL,
      action_date TEXT NOT NULL, old_title TEXT DEFAULT '', new_title TEXT DEFAULT '',
      old_salary REAL DEFAULT 0, new_salary REAL DEFAULT 0, reason TEXT DEFAULT '',
      FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS disciplinary_actions(
      id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL, action_type TEXT NOT NULL,
      action_date TEXT NOT NULL, details TEXT DEFAULT '', decision TEXT DEFAULT '',
      FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );
    """)

@app.route("/api/career-actions", methods=["GET","POST"])
def career_actions():
    if not auth(): return jsonify(error="غير مصرح"),401
    with connect() as c:
        if request.method=="GET":
            return jsonify([dict(r) for r in c.execute("""SELECT a.*,e.full_name,e.employee_no
              FROM career_actions a JOIN employees e ON e.id=a.employee_id
              ORDER BY a.action_date DESC,a.id DESC""")])
        x=request.get_json(silent=True) or {}
        try:
            c.execute("""INSERT INTO career_actions(employee_id,action_type,action_date,old_title,new_title,old_salary,new_salary,reason)
              VALUES(?,?,?,?,?,?,?,?)""",(int(x["employee_id"]),x["action_type"],x["action_date"],
              x.get("old_title",""),x.get("new_title",""),float(x.get("old_salary") or 0),
              float(x.get("new_salary") or 0),x.get("reason","")))
            if x.get("new_title") or x.get("new_salary"):
                c.execute("""UPDATE employees SET job_title=COALESCE(NULLIF(? ,''),job_title),
                  salary=CASE WHEN ? IS NULL OR ?='' THEN salary ELSE ? END WHERE id=?""",
                  (x.get("new_title",""),x.get("new_salary"),x.get("new_salary"),float(x.get("new_salary") or 0),int(x["employee_id"])))
            return jsonify(ok=True),201
        except (KeyError,ValueError,sqlite3.IntegrityError):
            return jsonify(error="تحقق من بيانات الموظف وقرار الترفيع أو التغيير"),400

@app.route("/api/disciplinary-actions", methods=["GET","POST"])
def disciplinary_actions():
    if not auth(): return jsonify(error="غير مصرح"),401
    with connect() as c:
        if request.method=="GET":
            return jsonify([dict(r) for r in c.execute("""SELECT a.*,e.full_name,e.employee_no
              FROM disciplinary_actions a JOIN employees e ON e.id=a.employee_id
              ORDER BY a.action_date DESC,a.id DESC""")])
        x=request.get_json(silent=True) or {}
        try:
            c.execute("""INSERT INTO disciplinary_actions(employee_id,action_type,action_date,details,decision)
              VALUES(?,?,?,?,?)""",(int(x["employee_id"]),x["action_type"],x["action_date"],x.get("details",""),x.get("decision","")))
            return jsonify(ok=True),201
        except (KeyError,ValueError,sqlite3.IntegrityError):
            return jsonify(error="تحقق من بيانات الموظف والإجراء"),400

@app.put("/api/employees/<int:employee_id>")
def update_employee(employee_id):
    if not auth(): return jsonify(error="غير مصرح"),401
    x=request.get_json(silent=True) or {}
    allowed=("full_name","phone","email","department_id","job_title","hire_date","status","salary")
    fields=[k for k in allowed if k in x]
    if not fields: return jsonify(error="لا توجد بيانات لتحديثها"),400
    values=[(x[k] or None) if k=="department_id" else x[k] for k in fields]
    sql="UPDATE employees SET "+",".join(k+"=?" for k in fields)+" WHERE id=?"
    try:
        with connect() as c:
            cur=c.execute(sql,values+[employee_id])
            if cur.rowcount==0: return jsonify(error="الموظف غير موجود"),404
        return jsonify(ok=True)
    except (sqlite3.IntegrityError,ValueError):
        return jsonify(error="تعذر تحديث بيانات الموظف"),400

@app.get("/api/reports/payroll.csv")
def payroll_csv():
    if not auth(): return "غير مصرح",401
    import csv,io
    from flask import Response
    with connect() as c:
        rows=c.execute("""SELECT e.employee_no,e.full_name,p.pay_month,p.basic_salary,p.allowances,
          p.deductions,p.net_salary,p.status,p.paid_on FROM payroll p JOIN employees e ON e.id=p.employee_id
          ORDER BY p.pay_month DESC,e.full_name""").fetchall()
    s=io.StringIO(); w=csv.writer(s)
    w.writerow(["رقم الموظف","الاسم","الشهر","الراتب الأساسي","المخصصات","الاستقطاعات","الصافي","الحالة","تاريخ الدفع"])
    w.writerows([tuple(r) for r in rows])
    return Response("\\ufeff"+s.getvalue(),mimetype="text/csv; charset=utf-8",
      headers={"Content-Disposition":"attachment; filename=payroll.csv"})

@app.get("/api/reports/attendance.csv")
def attendance_csv():
    if not auth(): return "غير مصرح",401
    import csv,io
    from flask import Response
    with connect() as c:
        rows=c.execute("""SELECT e.employee_no,e.full_name,a.work_date,a.check_in,a.check_out,a.status
          FROM attendance a JOIN employees e ON e.id=a.employee_id ORDER BY a.work_date DESC""").fetchall()
    s=io.StringIO(); w=csv.writer(s); w.writerow(["رقم الموظف","الاسم","التاريخ","الحضور","الانصراف","الحالة"])
    w.writerows([tuple(r) for r in rows])
    return Response("\\ufeff"+s.getvalue(),mimetype="text/csv; charset=utf-8",
      headers={"Content-Disposition":"attachment; filename=attendance.csv"})

# Schema migrations and additional administration modules
with connect() as c:
    cols=[r["name"] for r in c.execute("PRAGMA table_info(users)")]
    if "role" not in cols: c.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'hr'")
    c.execute("UPDATE users SET role='admin' WHERE username='admin'")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS service_events(
      id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL, event_type TEXT NOT NULL,
      event_date TEXT NOT NULL, reference_no TEXT DEFAULT '', details TEXT DEFAULT '',
      FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS employee_documents(
      id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL, document_type TEXT NOT NULL,
      document_name TEXT NOT NULL, reference_no TEXT DEFAULT '', issue_date TEXT DEFAULT '',
      expiry_date TEXT DEFAULT '', notes TEXT DEFAULT '',
      FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );
    """)

def is_admin():
    from flask import session
    return auth() and session.get("role")=="admin"

@app.route("/api/users", methods=["GET","POST"])
def users_admin():
    if not is_admin(): return jsonify(error="هذه العملية متاحة للمدير فقط"),403
    with connect() as c:
        if request.method=="GET":
            return jsonify([dict(r) for r in c.execute("SELECT id,username,role FROM users ORDER BY username")])
        x=request.get_json(silent=True) or {}
        username=(x.get("username") or "").strip(); password=x.get("password") or ""; role=x.get("role","hr")
        if len(username)<3 or len(password)<10 or role not in ("admin","hr","viewer"):
            return jsonify(error="اسم المستخدم 3 أحرف على الأقل، وكلمة المرور 10 أحرف، وصلاحية صحيحة مطلوبة"),400
        try:
            c.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",(username,generate_password_hash(password),role))
            return jsonify(ok=True),201
        except sqlite3.IntegrityError: return jsonify(error="اسم المستخدم مستخدم مسبقاً"),400

@app.delete("/api/users/<int:user_id>")
def delete_user_admin(user_id):
    if not is_admin(): return jsonify(error="هذه العملية متاحة للمدير فقط"),403
    from flask import session
    with connect() as c:
        target=c.execute("SELECT username FROM users WHERE id=?",(user_id,)).fetchone()
        if not target: return jsonify(error="المستخدم غير موجود"),404
        if target["username"]=="admin" or target["username"]==session.get("user"):
            return jsonify(error="لا يمكن حذف حساب المدير الأساسي أو الحساب المستخدم حالياً"),400
        c.execute("DELETE FROM users WHERE id=?",(user_id,))
    return jsonify(ok=True)

@app.route("/api/service-events", methods=["GET","POST"])
def service_events():
    if not auth(): return jsonify(error="غير مصرح"),401
    with connect() as c:
        if request.method=="GET":
            return jsonify([dict(r) for r in c.execute("""SELECT s.*,e.full_name,e.employee_no FROM service_events s
              JOIN employees e ON e.id=s.employee_id ORDER BY s.event_date DESC,s.id DESC""")])
        x=request.get_json(silent=True) or {}
        if not all(x.get(k) for k in ("employee_id","event_type","event_date")):
            return jsonify(error="الموظف ونوع الإجراء والتاريخ مطلوبة"),400
        try:
            c.execute("INSERT INTO service_events(employee_id,event_type,event_date,reference_no,details) VALUES(?,?,?,?,?)",
              (int(x["employee_id"]),x["event_type"],x["event_date"],x.get("reference_no",""),x.get("details","")))
            return jsonify(ok=True),201
        except (ValueError,sqlite3.IntegrityError): return jsonify(error="تعذر حفظ الإجراء؛ تحقق من رقم الموظف"),400

@app.route("/api/employee-documents", methods=["GET","POST"])
def employee_documents():
    if not auth(): return jsonify(error="غير مصرح"),401
    with connect() as c:
        if request.method=="GET":
            return jsonify([dict(r) for r in c.execute("""SELECT d.*,e.full_name,e.employee_no FROM employee_documents d
              JOIN employees e ON e.id=d.employee_id ORDER BY d.id DESC""")])
        x=request.get_json(silent=True) or {}
        if not all(x.get(k) for k in ("employee_id","document_type","document_name")):
            return jsonify(error="الموظف ونوع المستند واسمه مطلوبة"),400
        try:
            c.execute("""INSERT INTO employee_documents(employee_id,document_type,document_name,reference_no,issue_date,expiry_date,notes)
              VALUES(?,?,?,?,?,?,?)""",(int(x["employee_id"]),x["document_type"],x["document_name"],x.get("reference_no",""),x.get("issue_date",""),x.get("expiry_date",""),x.get("notes","")))
            return jsonify(ok=True),201
        except (ValueError,sqlite3.IntegrityError): return jsonify(error="تعذر حفظ المستند؛ تحقق من الموظف"),400
