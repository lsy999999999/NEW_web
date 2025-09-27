import os
from typing import Optional
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, Request, Form, Body
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from .database import Base, engine, get_db
from . import models
from .importer import import_excel
from .report_cards import generate_report_cards, get_scores_by_student
from .utils import hash_password, verify_password, ensure_dir
from .emailer import send_email

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")

app = FastAPI(title="成绩发布系统 (MVP+SPA)", version="0.2.0")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产改为你的域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")
GENERATED_DIR = os.path.join(BASE_DIR, "generated")
ensure_dir(GENERATED_DIR)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# --------- Seed ----------
from sqlalchemy.orm import Session as SASession
def seed_data():
    db: SASession = next(get_db())
    admin_email = os.getenv("ADMIN_EMAIL", "admin@example.com")
    admin_pw = os.getenv("ADMIN_PASSWORD", "admin123")
    if not db.query(models.Teacher).filter_by(email=admin_email).first():
        t = models.Teacher(name="管理员", email=admin_email, password_hash=hash_password(admin_pw))
        db.add(t); db.commit()
    t_email = os.getenv("SEED_TEACHER_EMAIL", "teacher1@example.com")
    t_name = os.getenv("SEED_TEACHER_NAME", "张老师")
    t_pw = os.getenv("SEED_TEACHER_PASSWORD", "teacher123")
    if not db.query(models.Teacher).filter_by(email=t_email).first():
        t = models.Teacher(name=t_name, email=t_email, password_hash=hash_password(t_pw))
        db.add(t); db.commit()
seed_data()

def get_current_teacher(request: Request, db: Session) -> Optional[models.Teacher]:
    email = request.session.get("email")
    if not email:
        return None
    return db.query(models.Teacher).filter_by(email=email).first()

# --------- Root & favicon ----------
@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/portal/login", status_code=302)

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    path = os.path.join(STATIC_DIR, "favicon.ico")
    if os.path.exists(path):
        return FileResponse(path, media_type="image/x-icon")
    return Response(status_code=204)

# --------- Portal (Jinja) ----------
@app.get("/portal/login", response_class=HTMLResponse)
def portal_login(request: Request):
    return templates.TemplateResponse("portal/login.html", {"request": request, "error": None})

@app.post("/portal/login", response_class=HTMLResponse)
def portal_do_login(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    teacher = db.query(models.Teacher).filter_by(email=email).first()
    if not teacher or not verify_password(password, teacher.password_hash):
        return templates.TemplateResponse("portal/login.html", {"request": request, "error": "账号或密码错误"})
    request.session["email"] = teacher.email
    return RedirectResponse(url="/portal/classes", status_code=302)

@app.get("/portal/logout")
def portal_logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/portal/login")

@app.get("/portal/classes", response_class=HTMLResponse)
def portal_my_classes(request: Request, db: Session = Depends(get_db)):
    teacher = get_current_teacher(request, db)
    if not teacher:
        return RedirectResponse("/portal/login")
    cls_ids = [m.class_id for m in teacher.classes]
    classes = db.query(models.Class).filter(models.Class.id.in_(cls_ids)).all()
    batches = db.query(models.ImportBatch).order_by(models.ImportBatch.created_at.desc()).limit(5).all()
    return templates.TemplateResponse("portal/classes.html", {"request": request, "teacher": teacher, "classes": classes, "batches": batches})

@app.get("/portal/students", response_class=HTMLResponse)
def portal_students(request: Request, class_id: int, batch_id: int, db: Session = Depends(get_db)):
    teacher = get_current_teacher(request, db)
    if not teacher:
        return RedirectResponse("/portal/login")
    authorized_class_ids = {m.class_id for m in teacher.classes}
    if class_id not in authorized_class_ids:
        raise HTTPException(status_code=403, detail="无权访问该班级")
    students = (
        db.query(models.Student)
        .join(models.Score, models.Score.student_id == models.Student.id)
        .filter(models.Student.class_id == class_id, models.Score.batch_id == batch_id)
        .group_by(models.Student.id).all()
    )
    clazz = db.query(models.Class).get(class_id)
    batch = db.query(models.ImportBatch).get(batch_id)
    return templates.TemplateResponse("portal/students.html", {"request": request, "teacher": teacher, "students": students, "clazz": clazz, "batch": batch})

@app.get("/portal/report", response_class=HTMLResponse)
def portal_report(request: Request, student_id: int, batch_id: int, db: Session = Depends(get_db)):
    teacher = get_current_teacher(request, db)
    if not teacher:
        return RedirectResponse("/portal/login")
    stu = db.query(models.Student).get(student_id)
    authorized_class_ids = {m.class_id for m in teacher.classes}
    if not stu or stu.class_id not in authorized_class_ids:
        raise HTTPException(status_code=403, detail="无权访问该学生")
    scores, total, avg = get_scores_by_student(db, batch_id, student_id)
    clazz = db.query(models.Class).get(stu.class_id)
    batch = db.query(models.ImportBatch).get(batch_id)
    teacher_map = db.query(models.ClassTeacherMap).filter_by(class_id=clazz.id).first()
    tch = db.query(models.Teacher).get(teacher_map.teacher_id) if teacher_map else None
    return templates.TemplateResponse("portal/report_card_view.html", {
        "request": request, "school_name": "示例中学", "term": batch.term if batch else "",
        "student": stu, "clazz": clazz, "teacher": tch, "scores": scores, "total": total, "avg": avg
    })

@app.post("/portal/ack")
def portal_ack(request: Request, class_id: int = Form(...), batch_id: int = Form(...), db: Session = Depends(get_db)):
    teacher = get_current_teacher(request, db)
    if not teacher:
        return RedirectResponse("/portal/login")
    ack = models.Acknowledgement(teacher_id=teacher.id, class_id=class_id, batch_id=batch_id, type='viewed')
    db.add(ack); db.commit()
    return RedirectResponse(url=f"/portal/students?class_id={class_id}&batch_id={batch_id}", status_code=302)

# --------- JSON APIs for SPA ----------
@app.post("/api/auth/login")
def api_login(request: Request, email: str = Form(None), password: str = Form(None), payload: dict = Body(None), db: Session = Depends(get_db)):
    if payload:
        email = payload.get("email"); password = payload.get("password")
    if not email or not password:
        raise HTTPException(status_code=400, detail="缺少邮箱或密码")
    teacher = db.query(models.Teacher).filter_by(email=email).first()
    if not teacher or not verify_password(password, teacher.password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    request.session["email"] = teacher.email
    return {"ok": True, "teacher": {"id": teacher.id, "name": teacher.name, "email": teacher.email}}

@app.post("/api/auth/logout")
def api_logout(request: Request):
    request.session.clear()
    return {"ok": True}

@app.get("/api/me")
def api_me(request: Request, db: Session = Depends(get_db)):
    t = get_current_teacher(request, db)
    if not t:
        raise HTTPException(status_code=401, detail="未登录")
    return {"id": t.id, "name": t.name, "email": t.email}

@app.get("/api/teacher/classes")
def api_teacher_classes(request: Request, db: Session = Depends(get_db)):
    t = get_current_teacher(request, db)
    if not t:
        raise HTTPException(status_code=401, detail="未登录")
    class_ids = [m.class_id for m in t.classes]
    classes = db.query(models.Class).filter(models.Class.id.in_(class_ids)).all()
    batches = db.query(models.ImportBatch).order_by(models.ImportBatch.created_at.desc()).limit(10).all()
    return {
        "classes": [{"id": c.id, "name": c.name} for c in classes],
        "batches": [{"id": b.id, "term": b.term, "status": b.status} for b in batches]
    }

@app.get("/api/teacher/students")
def api_teacher_students(request: Request, class_id: int, batch_id: int, db: Session = Depends(get_db)):
    t = get_current_teacher(request, db)
    if not t:
        raise HTTPException(status_code=401, detail="未登录")
    authorized = {m.class_id for m in t.classes}
    if class_id not in authorized:
        raise HTTPException(status_code=403, detail="无权访问该班级")
    students = (
        db.query(models.Student)
        .join(models.Score, models.Score.student_id == models.Student.id)
        .filter(models.Student.class_id == class_id, models.Score.batch_id == batch_id)
        .group_by(models.Student.id)
        .all()
    )
    return [{"id": s.id, "name": s.name, "student_no": s.student_no} for s in students]

@app.get("/api/report-card")
def api_report_card(request: Request, student_id: int, batch_id: int, db: Session = Depends(get_db)):
    t = get_current_teacher(request, db)
    if not t:
        raise HTTPException(status_code=401, detail="未登录")
    stu = db.query(models.Student).get(student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="学生不存在")
    authorized = {m.class_id for m in t.classes}
    if stu.class_id not in authorized:
        raise HTTPException(status_code=403, detail="无权访问该学生")
    scores, total, avg = get_scores_by_student(db, batch_id, student_id)
    clazz = db.query(models.Class).get(stu.class_id)
    batch = db.query(models.ImportBatch).get(batch_id)
    teacher_map = db.query(models.ClassTeacherMap).filter_by(class_id=clazz.id).first()
    tch = db.query(models.Teacher).get(teacher_map.teacher_id) if teacher_map else None
    return {
        "school_name": "示例中学",
        "term": batch.term if batch else "",
        "student": {"id": stu.id, "name": stu.name, "student_no": stu.student_no},
        "class": {"id": clazz.id, "name": clazz.name},
        "teacher": {"id": tch.id, "name": tch.name, "email": tch.email} if tch else None,
        "scores": scores,
        "total": total,
        "avg": round(avg, 2) if isinstance(avg, (int, float)) else None
    }

@app.post("/api/ack")
def api_ack(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    t = get_current_teacher(request, db)
    if not t:
        raise HTTPException(status_code=401, detail="未登录")
    class_id = int(payload.get("class_id")); batch_id = int(payload.get("batch_id"))
    ack = models.Acknowledgement(teacher_id=t.id, class_id=class_id, batch_id=batch_id, type='viewed')
    db.add(ack); db.commit()
    return {"ok": True}

# 更正（若模型存在）
try:
    models.CorrectionRequest  # type: ignore
    HAS_CORRECTION = True
except Exception:
    HAS_CORRECTION = False

@app.post("/api/corrections")
def api_corrections(request: Request, payload: dict = Body(...), db: Session = Depends(get_db)):
    if not HAS_CORRECTION:
        raise HTTPException(status_code=400, detail="未启用更正工作流")
    t = get_current_teacher(request, db)
    if not t:
        raise HTTPException(status_code=401, detail="未登录")
    student_id = int(payload.get("student_id")); batch_id = int(payload.get("batch_id"))
    field = str(payload.get("field")); new_value = str(payload.get("new_value")); note = str(payload.get("note") or "")
    stu = db.query(models.Student).get(student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="学生不存在")
    authorized = {m.class_id for m in t.classes}
    if stu.class_id not in authorized:
        raise HTTPException(status_code=403, detail="无权访问该学生")
    req = models.CorrectionRequest(batch_id=batch_id, student_id=student_id, field=field, proposed_value=new_value, remark=note, status='pending')
    db.add(req); db.commit(); db.refresh(req)
    return {"ok": True, "id": req.id}

# --------- Imports / ReportCards / Jobs ----------
@app.post("/imports/upload")
def upload_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".xlsx", ".xls"]:
        raise HTTPException(status_code=400, detail="请上传 Excel 文件 (.xlsx/.xls)")
    tmp_path = os.path.join(GENERATED_DIR, file.filename)
    with open(tmp_path, 'wb') as f:
        f.write(file.file.read())
    batch_id, report = import_excel(db, tmp_path, created_by="api")
    return {"batch_id": batch_id, "report": report}

@app.post("/report-cards/generate")
def api_generate(batch_id: int, db: Session = Depends(get_db)):
    tpl_dir = os.path.join(TEMPLATES_DIR)
    out_dir = os.path.join(GENERATED_DIR, f"batch_{batch_id}")
    cnt = generate_report_cards(db, batch_id, tpl_dir, out_dir)
    return {"generated": cnt, "out_dir": out_dir}

@app.post("/jobs/send")
def api_send(batch_id: int, db: Session = Depends(get_db)):
    host = os.getenv("SMTP_HOST"); port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER"); password = os.getenv("SMTP_PASS")
    from_addr = os.getenv("SMTP_FROM") or user
    if not all([host, port, from_addr]):
        raise HTTPException(status_code=400, detail="请先配置 SMTP 环境变量")
    job = models.SendJob(batch_id=batch_id, channel='email', status='running')
    db.add(job); db.commit(); db.refresh(job)

    students = (
        db.query(models.Student)
        .join(models.Score, models.Score.student_id == models.Student.id)
        .filter(models.Score.batch_id == batch_id)
        .group_by(models.Student.id).all()
    )
    batch = db.query(models.ImportBatch).get(batch_id)

    for stu in students:
        clazz = db.query(models.Class).get(stu.class_id)
        teacher_map = db.query(models.ClassTeacherMap).filter_by(class_id=clazz.id).first()
        tch = db.query(models.Teacher).get(teacher_map.teacher_id) if teacher_map else None
        if not tch or not tch.email:
            log = models.SendLog(job_id=job.id, teacher_id=None, student_id=stu.id, status='failed', reason='无班主任邮箱')
            db.add(log); db.commit(); continue
        scores, total, avg = get_scores_by_student(db, batch_id, stu.id)
        rows = ''.join([f"<tr><td>{r['subject']}</td><td>{'' if r['value'] is None else r['value']}</td><td>{r['note'] or ''}</td></tr>" for r in scores])
        body = f"""
        <p>尊敬的{tch.name}：您好！</p>
        <p>以下为学生 <b>{stu.name}</b>（学号：{stu.student_no}，班级：{clazz.name}）在 <b>{batch.term}</b> 的期末成绩：</p>
        <table border='1' cellpadding='6' cellspacing='0'>
          <tr><th>科目</th><th>分数</th><th>备注</th></tr>
          {rows}
        </table>
        <p>总分：{'' if total is None else total}；平均分：{'' if avg is None else round(avg,2)}</p>
        <p>如需查看网页版成绩单，请打开：<a href=\"http://127.0.0.1:8000/static/spa.html\">SPA 门户</a></p>
        <p style='color:#888'>本邮件由系统自动发送，请勿直接回复。</p>
        """
        try:
            send_email(host, port, user, password, from_addr, tch.email,
                       subject=f"{batch.term} 成绩单 - {stu.name}",
                       html_body=body, text_body=None)
            log = models.SendLog(job_id=job.id, teacher_id=tch.id, student_id=stu.id, status='success')
        except Exception as e:
            log = models.SendLog(job_id=job.id, teacher_id=tch.id if tch else None, student_id=stu.id, status='failed', reason=str(e)[:250])
        db.add(log); db.commit()

    job.status = 'done'; db.commit()
    return {"job_id": job.id, "status": job.status}
