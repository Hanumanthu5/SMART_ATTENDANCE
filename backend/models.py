from app import db, bcrypt
from flask_login import UserMixin
from datetime import datetime
import pytz

IST = pytz.timezone('Asia/Kolkata')

def now_ist():
    return datetime.now(IST).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(256))
    role = db.Column(db.String(20), default='student')  # 'admin' or 'student'
    created_at = db.Column(db.DateTime, default=now_ist)

    student = db.relationship('Student', backref='user', uselist=False)

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.email}>'


class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    roll_no = db.Column(db.String(20), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    class_name = db.Column(db.String(50), nullable=False)   # e.g. "CSE - A (III Year)"
    student_mobile = db.Column(db.String(15), nullable=False)
    father_mobile = db.Column(db.String(15), nullable=False)
    photo_path = db.Column(db.String(255))
    face_encoding = db.Column(db.Text)   # JSON array of 128 floats
    email = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=now_ist)

    attendance_records = db.relationship('AttendanceRecord', backref='student', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Student {self.roll_no}>'


class AttendanceRecord(db.Model):
    __tablename__ = 'attendance_records'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    slot_number = db.Column(db.Integer, nullable=False)   # 1-6
    slot_label = db.Column(db.String(30))                 # e.g. "09:40 - 10:40"
    status = db.Column(db.String(10), default='absent')   # 'present' or 'absent'
    detection_count = db.Column(db.Integer, default=0)
    manually_overridden = db.Column(db.Boolean, default=False)
    alert_sent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now_ist)
    updated_at = db.Column(db.DateTime, default=now_ist, onupdate=now_ist)

    __table_args__ = (
        db.UniqueConstraint('student_id', 'date', 'slot_number', name='unique_student_slot'),
    )

    def __repr__(self):
        return f'<AttendanceRecord {self.student_id} {self.date} slot{self.slot_number}>'


class CaptureEvent(db.Model):
    __tablename__ = 'capture_events'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    slot_number = db.Column(db.Integer, nullable=False)
    capture_index = db.Column(db.Integer, nullable=False)  # 1-4
    confidence = db.Column(db.Float)
    captured_at = db.Column(db.DateTime, default=now_ist)

    def __repr__(self):
        return f'<CaptureEvent s{self.student_id} slot{self.slot_number} cap{self.capture_index}>'
