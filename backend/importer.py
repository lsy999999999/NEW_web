from typing import List, Dict, Any, Tuple
import pandas as pd
from sqlalchemy.orm import Session
from . import models
from .utils import ensure_dir

REQUIRED_COLUMNS = ["学号", "姓名", "班级", "班主任姓名", "班主任邮箱", "学期"]

def detect_subjects(df: pd.DataFrame) -> List[str]:
    return [c for c in df.columns if c not in REQUIRED_COLUMNS]

def upsert_teacher(db: Session, name: str, email: str, password_hash: str = "") -> models.Teacher:
    t = db.query(models.Teacher).filter_by(email=email).first()
    if t: return t
    t = models.Teacher(name=name, email=email, password_hash=password_hash or "$2b$12$w7xI3y9rXJQv9F3W8b6S0eY1Qy6zW2bM0Qz9bVvG7J3Z9sQabCd2.")  # 'teacher123'
    db.add(t); db.commit(); db.refresh(t)
    return t

def upsert_class(db: Session, class_name: str) -> models.Class:
    c = db.query(models.Class).filter_by(name=class_name).first()
    if c: return c
    c = models.Class(name=class_name)
    db.add(c); db.commit(); db.refresh(c)
    return c

def bind_teacher_class(db: Session, teacher: models.Teacher, clazz: models.Class):
    mapping = db.query(models.ClassTeacherMap).filter_by(class_id=clazz.id, teacher_id=teacher.id).first()
    if not mapping:
        mapping = models.ClassTeacherMap(class_id=clazz.id, teacher_id=teacher.id)
        db.add(mapping); db.commit()

def upsert_student(db: Session, student_no: str, name: str, clazz: models.Class) -> models.Student:
    s = db.query(models.Student).filter_by(student_no=student_no).first()
    if s:
        s.name = name
        s.class_id = clazz.id
        db.commit(); db.refresh(s)
        return s
    s = models.Student(student_no=student_no, name=name, class_id=clazz.id)
    db.add(s); db.commit(); db.refresh(s)
    return s

def get_or_create_subject(db: Session, name: str) -> models.Subject:
    sub = db.query(models.Subject).filter_by(name=name).first()
    if sub: return sub
    sub = models.Subject(name=name)
    db.add(sub); db.commit(); db.refresh(sub)
    return sub

def import_excel(db: Session, file_path: str, created_by: str = None) -> Tuple[int, Dict[str, Any]]:
    df = pd.read_excel(file_path, engine='openpyxl')
    cols = list(df.columns)
    missing = [c for c in REQUIRED_COLUMNS if c not in cols]
    if missing:
        raise ValueError(f"缺少必填列: {missing}")

    subjects = detect_subjects(df)

    batch = models.ImportBatch(term=str(df["学期"].iloc[0]), created_by=created_by or "system")
    db.add(batch); db.commit(); db.refresh(batch)

    report = {"total": len(df), "created_students": 0, "created_teachers": 0, "subjects": subjects}
    created_teacher_emails = set()

    # Pre-create subjects
    sub_map = {name: get_or_create_subject(db, name) for name in subjects}

    for _, row in df.iterrows():
        student_no = str(row["学号"]).strip()
        name = str(row["姓名"]).strip()
        class_name = str(row["班级"]).strip()
        t_name = str(row["班主任姓名"]).strip()
        t_email = str(row["班主任邮箱"]).strip()

        teacher = upsert_teacher(db, t_name, t_email)
        if t_email not in created_teacher_emails:
            report["created_teachers"] += 1
            created_teacher_emails.add(t_email)

        clazz = upsert_class(db, class_name)
        bind_teacher_class(db, teacher, clazz)

        student = upsert_student(db, student_no, name, clazz)
        report["created_students"] += 1

        for sub in subjects:
            val = row.get(sub, None)
            note = None
            if pd.isna(val):
                value = None
            else:
                try:
                    value = float(val)
                except Exception:
                    note = str(val)
                    value = None
            rec = models.Score(batch_id=batch.id, student_id=student.id, subject_id=sub_map[sub].id, value=value, note=note)
            db.add(rec)
        db.commit()

    batch.report = str(report)
    db.commit()
    return batch.id, report
