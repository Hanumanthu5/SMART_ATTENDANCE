import json
import base64
import numpy as np
from datetime import date
from flask import Blueprint, render_template, request, jsonify, current_app
from flask_login import login_required, current_user
from app import db, socketio
from backend.models import Student, AttendanceRecord, CaptureEvent
from backend.utils.face_utils import match_face_from_frame
from backend.utils.slot_utils import SLOTS, get_current_slot, get_slot_label
from backend.utils.whatsapp import send_absence_alert

scanner_bp = Blueprint('scanner', __name__)

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            return jsonify({'error': 'Unauthorized'}), 403
        return f(*args, **kwargs)
    return decorated


@scanner_bp.route('/live')
@login_required
def live():
    if current_user.role != 'admin':
        from flask import redirect, url_for
        return redirect(url_for('auth.login'))
    current_slot = get_current_slot()
    return render_template('admin/scanner.html', slots=SLOTS, current_slot=current_slot)


@scanner_bp.route('/process_frame', methods=['POST'])
@login_required
@admin_required
def process_frame():
    """Receive a base64 frame, run face recognition, return matches."""
    data = request.get_json()
    frame_b64 = data.get('frame')
    slot_number = data.get('slot_number')
    capture_index = data.get('capture_index', 1)

    if not frame_b64 or not slot_number:
        return jsonify({'error': 'Missing data'}), 400

    # Decode base64 image
    try:
        img_bytes = base64.b64decode(frame_b64.split(',')[-1])
        nparr = np.frombuffer(img_bytes, np.uint8)
        import cv2
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception as e:
        return jsonify({'error': f'Frame decode error: {str(e)}'}), 400

    # Load all students with encodings
    students = Student.query.filter(
        Student.is_active == True,
        Student.face_encoding != None
    ).all()

    known_encodings = []
    known_ids = []
    for s in students:
        try:
            enc = json.loads(s.face_encoding)
            known_encodings.append(np.array(enc))
            known_ids.append(s.id)
        except:
            continue

    threshold = current_app.config.get('FACE_MATCH_THRESHOLD', 0.5)
    matches = match_face_from_frame(frame, known_encodings, known_ids, threshold)

    today = date.today()
    results = []

    for match in matches:
        student = Student.query.get(match['student_id'])
        if not student:
            continue

        # Record capture event
        capture = CaptureEvent(
            student_id=student.id,
            date=today,
            slot_number=slot_number,
            capture_index=capture_index,
            confidence=match['confidence']
        )
        db.session.add(capture)

        # Count detections in this slot today
        detection_count = CaptureEvent.query.filter_by(
            student_id=student.id,
            date=today,
            slot_number=slot_number
        ).count() + 1  # +1 for current

        # Update or create attendance record
        record = AttendanceRecord.query.filter_by(
            student_id=student.id,
            date=today,
            slot_number=slot_number
        ).first()

        if not record:
            record = AttendanceRecord(
                student_id=student.id,
                date=today,
                slot_number=slot_number,
                slot_label=get_slot_label(slot_number),
                detection_count=0
            )
            db.session.add(record)

        record.detection_count = detection_count
        if detection_count >= 2:
            record.status = 'present'

        results.append({
            'student_id': student.id,
            'roll_no': student.roll_no,
            'name': student.full_name,
            'confidence': round(match['confidence'] * 100, 1),
            'detection_count': detection_count,
            'status': record.status,
            'bbox': match.get('bbox')
        })

    db.session.commit()

    # Emit via WebSocket for real-time UI update
    socketio.emit('detection_update', {'matches': results, 'slot': slot_number})

    return jsonify({'matches': results, 'total_faces': len(matches)})


@scanner_bp.route('/finalize_slot', methods=['POST'])
@login_required
@admin_required
def finalize_slot():
    """Called when a slot ends – mark absent students and send alerts."""
    data = request.get_json()
    slot_number = data.get('slot_number')
    today = date.today()

    students = Student.query.filter_by(is_active=True).all()
    absent_students = []

    for student in students:
        record = AttendanceRecord.query.filter_by(
            student_id=student.id,
            date=today,
            slot_number=slot_number
        ).first()

        if not record:
            record = AttendanceRecord(
                student_id=student.id,
                date=today,
                slot_number=slot_number,
                slot_label=get_slot_label(slot_number),
                status='absent'
            )
            db.session.add(record)

        if record.status == 'absent' and not record.alert_sent:
            absent_students.append(student)
            record.alert_sent = True

    db.session.commit()

    # Send WhatsApp alerts
    for student in absent_students:
        send_absence_alert(student, slot_number, today)

    return jsonify({
        'finalized': slot_number,
        'absent_count': len(absent_students),
        'alerts_sent': len(absent_students)
    })


@scanner_bp.route('/slot_status/<int:slot_number>')
@login_required
def slot_status(slot_number):
    today = date.today()
    records = AttendanceRecord.query.filter_by(date=today, slot_number=slot_number).all()
    present = sum(1 for r in records if r.status == 'present')
    total = Student.query.filter_by(is_active=True).count()
    return jsonify({'present': present, 'absent': total - present, 'total': total})
