from datetime import datetime, time
import pytz

IST = pytz.timezone('Asia/Kolkata')

SLOTS = [
    {'number': 1, 'label': '09:40 - 10:40', 'start': time(9, 40),  'end': time(10, 40)},
    {'number': 2, 'label': '10:40 - 11:40', 'start': time(10, 40), 'end': time(11, 40)},
    {'number': 3, 'label': '11:40 - 12:40', 'start': time(11, 40), 'end': time(12, 40)},
    {'number': 4, 'label': '13:20 - 14:20', 'start': time(13, 20), 'end': time(14, 20)},
    {'number': 5, 'label': '14:20 - 15:20', 'start': time(14, 20), 'end': time(15, 20)},
    {'number': 6, 'label': '15:20 - 16:20', 'start': time(15, 20), 'end': time(16, 20)},
]

# Capture offsets within each slot (minutes from slot start)
CAPTURE_OFFSETS = [0, 15, 30, 45]


def get_current_slot():
    """Return the current slot dict or None if no slot is active."""
    now = datetime.now(IST).time()
    for slot in SLOTS:
        if slot['start'] <= now < slot['end']:
            return slot
    return None


def get_slot_label(slot_number: int) -> str:
    for slot in SLOTS:
        if slot['number'] == slot_number:
            return slot['label']
    return ''


def get_capture_index(slot_number: int) -> int | None:
    """
    Return which capture index (1-4) we are currently in for a given slot,
    or None if not in an active capture window.
    """
    slot = next((s for s in SLOTS if s['number'] == slot_number), None)
    if not slot:
        return None

    now_dt = datetime.now(IST)
    slot_start = now_dt.replace(
        hour=slot['start'].hour,
        minute=slot['start'].minute,
        second=0, microsecond=0
    )
    elapsed_minutes = (now_dt - slot_start).total_seconds() / 60

    for idx, offset in enumerate(CAPTURE_OFFSETS):
        # Each capture window is 2 minutes wide
        if offset <= elapsed_minutes < offset + 2:
            return idx + 1
    return None
