from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz, logging
from datetime import date

logger = logging.getLogger(__name__)
IST = pytz.timezone('Asia/Kolkata')

_scheduler = None

def start_scheduler(app):
    global _scheduler
    if _scheduler and _scheduler.running:
        return

    _scheduler = BackgroundScheduler(timezone=IST)

    # Finalize each slot 5 minutes after it ends
    slot_end_times = [
        (10, 45, 1), (11, 45, 2), (12, 45, 3),
        (14, 25, 4), (15, 25, 5), (16, 25, 6)
    ]

    for hour, minute, slot_num in slot_end_times:
        _scheduler.add_job(
            func=lambda sn=slot_num: _finalize_slot(app, sn),
            trigger=CronTrigger(hour=hour, minute=minute, day_of_week='mon-sat'),
            id=f'finalize_slot_{slot_num}',
            replace_existing=True
        )

    _scheduler.start()
    logger.info("✅ Scheduler started — auto-finalize jobs registered.")


def _finalize_slot(app, slot_number: int):
    with app.app_context():
        from app import db
        from backend.models import Student, AttendanceRecord
        from backend.utils.slot_utils import get_slot_label
        from backend.utils.whatsapp import send_absence_alert

        today = date.today()
        students = Student.query.filter_by(is_active=True).all()
        absent_count = 0

        for student in students:
            record = AttendanceRecord.query.filter_by(
                student_id=student.id, date=today, slot_number=slot_number
            ).first()

            if not record:
                record = AttendanceRecord(
                    student_id=student.id, date=today,
                    slot_number=slot_number,
                    slot_label=get_slot_label(slot_number),
                    status='absent'
                )
                db.session.add(record)

            if record.status == 'absent' and not record.alert_sent:
                send_absence_alert(student, slot_number, today)
                record.alert_sent = True
                absent_count += 1

        db.session.commit()
        logger.info(f"[Scheduler] Slot {slot_number} finalized. Absent: {absent_count}")
