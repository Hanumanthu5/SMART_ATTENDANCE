import os
import json
import uuid
from datetime import date, timedelta
from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from backend.models import User, Student, AttendanceRecord
from backend.utils.face_utils import extract_face_encoding
from backend.utils.slot_utils import SLOTS, get_current_slot, get_slot_label

admin_bp = Blueprint('admin', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    today = date.today()
    total_students = Student.query.filter_by(is_active=True).count()
    today_records = AttendanceRecord.query.filter_by(date=today).all()
    present_today = sum(1 for r in today_records if r.status == 'present')
    absent_today = total_students - present_today if total_students > 0 else 0
    attendance_pct = round((present_today / total_students * 100), 1) if total_students > 0 else 0
    current_slot = get_current_slot()
    students = Student.query.filter_by(is_active=True).order_by(Student.roll_no).all()
    return render_template('admin/dashboard.html',
        total_students=total_students,
        present_today=present_today,
        absent_today=absent_today,
        attendance_pct=attendance_pct,
        current_slot=current_slot,
        slots=SLOTS,
        students=students,
        today=today
    )


@admin_bp.route('/students')
@login_required
@admin_required
def students():
    q = request.args.get('q', '')
    query = Student.query.filter_by(is_active=True)
    if q:
        query = query.filter(
            (Student.full_name.ilike(f'%{q}%')) |
            (Student.roll_no.ilike(f'%{q}%')) |
            (Student.class_name.ilike(f'%{q}%'))
        )
    students = query.order_by(Student.roll_no).all()
    return render_template('admin/students.html', students=students, q=q)


@admin_bp.route('/students/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_student():
    if request.method == 'POST':
        roll_no = request.form.get('roll_no', '').strip().upper()
        full_name = request.form.get('full_name', '').strip()
        class_name = request.form.get('class_name', '').strip()
        student_mobile = request.form.get('student_mobile', '').strip()
        father_mobile = request.form.get('father_mobile', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if Student.query.filter_by(roll_no=roll_no).first():
            flash(f'Roll No {roll_no} already exists.', 'danger')
            return render_template('admin/student_form.html', action='add')

        photo = request.files.get('photo')
        photo_path = None
        face_encoding = None

        if photo and allowed_file(photo.filename):
            filename = f"{roll_no}_{uuid.uuid4().hex[:8]}.jpg"
            photo_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            photo.save(photo_path)
            encoding = extract_face_encoding(photo_path)
            if encoding is not None:
                face_encoding = json.dumps(encoding.tolist())
            else:
                flash('⚠️ No face detected in photo. Student saved but face recognition disabled.', 'warning')
        else:
            flash('⚠️ No valid photo uploaded. Face recognition disabled for this student.', 'warning')

        # Create login user for student
        user = None
        if email and password:
            if User.query.filter_by(email=email).first():
                flash(f'Email {email} already in use.', 'danger')
                return render_template('admin/student_form.html', action='add')
            user = User(email=email, name=full_name, role='student')
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

        student = Student(
            user_id=user.id if user else None,
            roll_no=roll_no,
            full_name=full_name,
            class_name=class_name,
            student_mobile=student_mobile,
            father_mobile=father_mobile,
            email=email,
            photo_path=f'uploads/{os.path.basename(photo_path)}' if photo_path else None,
            face_encoding=face_encoding
        )
        db.session.add(student)
        db.session.commit()
        flash(f'✅ Student {full_name} ({roll_no}) registered successfully!', 'success')
        return redirect(url_for('admin.students'))

    return render_template('admin/student_form.html', action='add')


@admin_bp.route('/students/edit/<int:student_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_student(student_id):
    student = Student.query.get_or_404(student_id)
    if request.method == 'POST':
        student.full_name = request.form.get('full_name', '').strip()
        student.class_name = request.form.get('class_name', '').strip()
        student.student_mobile = request.form.get('student_mobile', '').strip()
        student.father_mobile = request.form.get('father_mobile', '').strip()
        student.email = request.form.get('email', '').strip()

        photo = request.files.get('photo')
        if photo and allowed_file(photo.filename):
            filename = f"{student.roll_no}_{uuid.uuid4().hex[:8]}.jpg"
            photo_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            photo.save(photo_path)
            encoding = extract_face_encoding(photo_path)
            if encoding is not None:
                student.face_encoding = json.dumps(encoding.tolist())
                student.photo_path = f'uploads/{os.path.basename(photo_path)}'
                flash('✅ Photo and face encoding updated.', 'success')
            else:
                flash('⚠️ No face detected in new photo.', 'warning')

        db.session.commit()
        flash(f'✅ Student {student.full_name} updated.', 'success')
        return redirect(url_for('admin.students'))

    return render_template('admin/student_form.html', action='edit', student=student)


@admin_bp.route('/students/delete/<int:student_id>', methods=['POST'])
@login_required
@admin_required
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    student.is_active = False
    db.session.commit()
    flash(f'Student {student.full_name} removed.', 'info')
    return redirect(url_for('admin.students'))


@admin_bp.route('/attendance')
@login_required
@admin_required
def attendance():
    selected_date_str = request.args.get('date', str(date.today()))
    selected_class = request.args.get('class_name', '')
    selected_slot = request.args.get('slot', '')
    try:
        selected_date = date.fromisoformat(selected_date_str)
    except:
        selected_date = date.today()

    students_q = Student.query.filter_by(is_active=True)
    if selected_class:
        students_q = students_q.filter(Student.class_name == selected_class)
    students = students_q.order_by(Student.roll_no).all()

    records = {}
    for rec in AttendanceRecord.query.filter_by(date=selected_date).all():
        records[(rec.student_id, rec.slot_number)] = rec

    classes = db.session.query(Student.class_name).distinct().all()
    classes = [c[0] for c in classes]

    return render_template('admin/attendance.html',
        students=students,
        records=records,
        selected_date=selected_date,
        selected_class=selected_class,
        selected_slot=int(selected_slot) if selected_slot else None,
        slots=SLOTS,
        classes=classes
    )


@admin_bp.route('/attendance/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_attendance():
    data = request.get_json()
    student_id = data.get('student_id')
    slot_number = data.get('slot_number')
    rec_date = date.fromisoformat(data.get('date'))

    record = AttendanceRecord.query.filter_by(
        student_id=student_id, date=rec_date, slot_number=slot_number
    ).first()

    if record:
        record.status = 'absent' if record.status == 'present' else 'present'
        record.manually_overridden = True
    else:
        record = AttendanceRecord(
            student_id=student_id, date=rec_date,
            slot_number=slot_number,
            slot_label=get_slot_label(slot_number),
            status='present', manually_overridden=True
        )
        db.session.add(record)

    db.session.commit()
    return jsonify({'status': record.status})


@admin_bp.route('/api/stats')
@login_required
@admin_required
def api_stats():
    today = date.today()
    total = Student.query.filter_by(is_active=True).count()
    present = AttendanceRecord.query.filter_by(date=today, status='present').count()
    return jsonify({'total': total, 'present': present, 'absent': total - present,
                    'pct': round(present/total*100, 1) if total else 0})
