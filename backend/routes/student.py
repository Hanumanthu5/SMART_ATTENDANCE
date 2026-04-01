from datetime import date, timedelta
from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user
from app import db
from backend.models import Student, AttendanceRecord
from backend.utils.slot_utils import SLOTS

student_bp = Blueprint('student', __name__)

def student_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'student':
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@student_bp.route('/dashboard')
@login_required
@student_required
def dashboard():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        return render_template('student/no_profile.html')

    today = date.today()
    # Last 30 days attendance
    thirty_days_ago = today - timedelta(days=30)
    records = AttendanceRecord.query.filter(
        AttendanceRecord.student_id == student.id,
        AttendanceRecord.date >= thirty_days_ago
    ).order_by(AttendanceRecord.date.desc(), AttendanceRecord.slot_number).all()

    # Today's records
    today_records = [r for r in records if r.date == today]

    # Stats
    total_slots = len(records)
    present_slots = sum(1 for r in records if r.status == 'present')
    attendance_pct = round(present_slots / total_slots * 100, 1) if total_slots else 0

    return render_template('student/dashboard.html',
        student=student,
        records=records,
        today_records=today_records,
        total_slots=total_slots,
        present_slots=present_slots,
        attendance_pct=attendance_pct,
        slots=SLOTS,
        today=today
    )
