from typing import Dict, List
import os
from sqlalchemy.orm import Session
from fastapi import HTTPException
from jinja2 import Environment, FileSystemLoader, select_autoescape
from . import models
from .utils import ensure_dir

def build_env(template_dir: str):
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=select_autoescape(['html', 'xml'])
    )
    return env

def get_scores_by_student(db: Session, batch_id: int, student_id: int):
    q = (
        db.query(models.Score, models.Subject.name)
        .join(models.Subject, models.Score.subject_id == models.Subject.id)
        .filter(models.Score.batch_id == batch_id, models.Score.student_id == student_id)
        .all()
    )
    rows = []
    total = 0.0
    count = 0
    for s, sub_name in q:
        rows.append({"subject": sub_name, "value": s.value, "note": s.note})
        if s.value is not None:
            total += s.value
            count += 1
    avg = (total / count) if count else None
    return rows, total if count else None, avg

def generate_report_cards(db: Session, batch_id: int, template_dir: str, out_dir: str) -> int:
    batch = db.query(models.ImportBatch).get(batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="批次不存在")
    env = build_env(template_dir)
    tpl = env.get_template("report_card.html")

    ensure_dir(out_dir)

    # 学生列表（按班级）
    students = (
        db.query(models.Student)
        .join(models.Score, models.Score.student_id == models.Student.id)
        .filter(models.Score.batch_id == batch_id)
        .group_by(models.Student.id)
        .all()
    )
    cnt = 0
    for stu in students:
        scores, total, avg = get_scores_by_student(db, batch_id, stu.id)
        clazz = db.query(models.Class).get(stu.class_id)
        teacher_map = db.query(models.ClassTeacherMap).filter_by(class_id=clazz.id).first()
        teacher = db.query(models.Teacher).get(teacher_map.teacher_id) if teacher_map else None

        html = tpl.render(
            school_name="示例中学",
            term=batch.term,
            student=stu,
            clazz=clazz,
            teacher=teacher,
            scores=scores,
            total=total,
            avg=avg,
        )
        fname = f"batch{batch_id}_stu{stu.id}.html"
        fpath = os.path.join(out_dir, fname)
        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(html)

        # upsert report_card
        rc = (
            db.query(models.ReportCard)
            .filter_by(student_id=stu.id, batch_id=batch_id)
            .first()
        )
        if rc:
            rc.path = fpath
            rc.status = 'draft'
            rc.version = rc.version + 1
        else:
            rc = models.ReportCard(student_id=stu.id, batch_id=batch_id, status='draft', version=1, path=fpath)
            db.add(rc)
        cnt += 1
    db.commit()
    return cnt
