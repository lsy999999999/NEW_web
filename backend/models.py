from sqlalchemy import Column, Integer, String, ForeignKey, Float, DateTime, Text, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Teacher(Base):
    __tablename__ = 'teachers'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False, default='')
    is_active = Column(Boolean, default=True)
    classes = relationship("ClassTeacherMap", back_populates="teacher")

class Class(Base):
    __tablename__ = 'classes'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    grade = Column(String, nullable=True)
    teachers = relationship("ClassTeacherMap", back_populates="clazz")
    students = relationship("Student", back_populates="clazz")

class ClassTeacherMap(Base):
    __tablename__ = 'class_teacher_map'
    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey('classes.id'))
    teacher_id = Column(Integer, ForeignKey('teachers.id'))
    start_at = Column(DateTime, default=datetime.utcnow)
    end_at = Column(DateTime, nullable=True)
    clazz = relationship("Class", back_populates="teachers")
    teacher = relationship("Teacher", back_populates="classes")
    __table_args__ = (UniqueConstraint('class_id', 'teacher_id', name='uix_class_teacher'),)

class Student(Base):
    __tablename__ = 'students'
    id = Column(Integer, primary_key=True, index=True)
    student_no = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    class_id = Column(Integer, ForeignKey('classes.id'))
    clazz = relationship("Class", back_populates="students")
    scores = relationship("Score", back_populates="student")

class Subject(Base):
    __tablename__ = 'subjects'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)

class ImportBatch(Base):
    __tablename__ = 'import_batches'
    id = Column(Integer, primary_key=True, index=True)
    term = Column(String, nullable=False)
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default='draft')  # draft / locked / published
    report = Column(Text, nullable=True)     # 校验报告 JSON

class Score(Base):
    __tablename__ = 'scores'
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey('import_batches.id'))
    student_id = Column(Integer, ForeignKey('students.id'))
    subject_id = Column(Integer, ForeignKey('subjects.id'))
    value = Column(Float, nullable=True)  # 可为 None 代表缺考
    note = Column(String, nullable=True)  # 缺考/免修等
    student = relationship("Student", back_populates="scores")
    subject = relationship("Subject")

class ReportCard(Base):
    __tablename__ = 'report_cards'
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey('students.id'))
    batch_id = Column(Integer, ForeignKey('import_batches.id'))
    status = Column(String, default='draft')  # draft/published
    version = Column(Integer, default=1)
    path = Column(String, nullable=True)      # HTML 文件路径
    access_url = Column(String, nullable=True)
    published_at = Column(DateTime, nullable=True)

class SendJob(Base):
    __tablename__ = 'send_jobs'
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey('import_batches.id'))
    channel = Column(String, default='email')
    status = Column(String, default='pending')   # pending/running/done/failed
    created_at = Column(DateTime, default=datetime.utcnow)

class SendLog(Base):
    __tablename__ = 'send_logs'
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey('send_jobs.id'))
    teacher_id = Column(Integer, ForeignKey('teachers.id'))
    student_id = Column(Integer, ForeignKey('students.id'))
    status = Column(String, default='pending')  # success/failed
    reason = Column(String, nullable=True)
    provider_msg_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class ViewLog(Base):
    __tablename__ = 'view_logs'
    id = Column(Integer, primary_key=True, index=True)
    object_type = Column(String)  # report_card/email_link
    object_id = Column(Integer)
    teacher_id = Column(Integer, ForeignKey('teachers.id'))
    user_agent = Column(String, nullable=True)
    ip = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Acknowledgement(Base):
    __tablename__ = 'acknowledgements'
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey('teachers.id'))
    class_id = Column(Integer, ForeignKey('classes.id'))
    batch_id = Column(Integer, ForeignKey('import_batches.id'))
    type = Column(String, default='viewed')  # viewed/signed
    created_at = Column(DateTime, default=datetime.utcnow)

# 可选：更正请求表
class CorrectionRequest(Base):
    __tablename__ = 'correction_requests'
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey('import_batches.id'))
    student_id = Column(Integer, ForeignKey('students.id'))
    field = Column(String, nullable=False)          # 被更正字段名（科目/学号/姓名等）
    proposed_value = Column(String, nullable=False) # 建议值
    remark = Column(Text, nullable=True)
    status = Column(String, default='pending')      # pending/accepted/rejected
    handled_by = Column(String, nullable=True)
    handled_at = Column(DateTime, nullable=True)
