import os
import logging
from datetime import date

logger = logging.getLogger(__name__)

try:
    from twilio.rest import Client
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False
    logger.warning("⚠️  twilio not installed. WhatsApp alerts disabled.")


def send_absence_alert(student, slot_number: int, attendance_date: date):
    """
    Send a WhatsApp message to the student's father mobile number
    informing them of an absence.
    """
    account_sid = os.getenv('TWILIO_ACCOUNT_SID')
    auth_token = os.getenv('TWILIO_AUTH_TOKEN')
    from_number = os.getenv('TWILIO_WHATSAPP_FROM', 'whatsapp:+14155238886')

    if not TWILIO_AVAILABLE:
        logger.info(f"[MOCK WhatsApp] Absent alert for {student.full_name} (slot {slot_number})")
        return False

    if not account_sid or not auth_token or 'your_twilio' in account_sid:
        logger.info(f"[MOCK WhatsApp] Twilio not configured. Would alert: {student.father_mobile}")
        return False

    try:
        client = Client(account_sid, auth_token)
        to_number = f"whatsapp:+91{student.father_mobile}"

        from backend.utils.slot_utils import get_slot_label
        slot_label = get_slot_label(slot_number)

        message_body = (
            f"📚 *Attendance Alert*\n\n"
            f"Dear Parent,\n\n"
            f"Your ward *{student.full_name}* (Roll No: {student.roll_no}) "
            f"was marked *ABSENT* for the slot:\n"
            f"🕐 *{slot_label}* on *{attendance_date.strftime('%d %B %Y')}*\n\n"
            f"Class: {student.class_name}\n\n"
            f"Please contact the institution for clarification.\n\n"
            f"— Smart Attendance System"
        )

        msg = client.messages.create(
            from_=from_number,
            body=message_body,
            to=to_number
        )
        logger.info(f"✅ WhatsApp sent to {student.father_mobile}: {msg.sid}")
        return True

    except Exception as e:
        logger.error(f"❌ WhatsApp error for {student.father_mobile}: {e}")
        return False
