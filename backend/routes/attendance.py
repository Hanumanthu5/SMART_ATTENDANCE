from datetime import date, timedelta
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from app import db
from backend.models import Student, AttendanceRecord
from backend.utils.slot_utils import SLOTS

attendance_bp = Blueprint('attendance', __name__)


@attendance_bp.route('/report')
@login_required
def report():
    if current_user.role != 'admin':
        from flask import redirect, url_for
        return redirect(url_for('auth.login'))

    selected_class = request.args.get('class_name', '')
    from_date_str = request.args.get('from_date', str(date.today() - timedelta(days=7)))
    to_date_str = request.args.get('to_date', str(date.today()))

    try:
        from_date = date.fromisoformat(from_date_str)
        to_date = date.fromisoformat(to_date_str)
    except:
        from_date = date.today() - timedelta(days=7)
        to_date = date.today()

    students_q = Student.query.filter_by(is_active=True)
    if selected_class:
        students_q = students_q.filter(Student.class_name == selected_class)
    students = students_q.order_by(Student.roll_no).all()

    # Build attendance matrix
    matrix = {}
    for student in students:
        records = AttendanceRecord.query.filter(
            AttendanceRecord.student_id == student.id,
            AttendanceRecord.date >= from_date,
            AttendanceRecord.date <= to_date
        ).all()
        present = sum(1 for r in records if r.status == 'present')
        total = len(records) if records else 0
        matrix[student.id] = {
            'present': present,
            'total': total,
            'pct': round(present/total*100, 1) if total else 0,
            'records': {(r.date, r.slot_number): r.status for r in records}
        }

    classes = db.session.query(Student.class_name).distinct().all()
    classes = [c[0] for c in classes]

    return render_template('admin/report.html',
        students=students,
        matrix=matrix,
        from_date=from_date,
        to_date=to_date,
        selected_class=selected_class,
        classes=classes,
        slots=SLOTS
    )


@attendance_bp.route('/api/student_records/<int:student_id>')
@login_required
def student_records(student_id):
    if current_user.role == 'student':
        from backend.models import Student as S
        own = S.query.filter_by(user_id=current_user.id).first()
        if not own or own.id != student_id:
            return jsonify({'error': 'Forbidden'}), 403

    records = AttendanceRecord.query.filter_by(student_id=student_id).order_by(
        AttendanceRecord.date.desc(), AttendanceRecord.slot_number
    ).limit(50).all()

    return jsonify([{
        'date': str(r.date),
        'slot': r.slot_number,
        'slot_label': r.slot_label,
        'status': r.status,
        'detections': r.detection_count
    } for r in records])
