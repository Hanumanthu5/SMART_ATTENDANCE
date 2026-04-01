"""
Face utility functions using the `face_recognition` library (dlib + CNN).
On first import it tries to import face_recognition; if not installed it
falls back to a stub so the app can still start.
"""
import logging
import numpy as np

logger = logging.getLogger(__name__)

try:
    import face_recognition
    FR_AVAILABLE = True
    logger.info("✅ face_recognition library loaded.")
except ImportError:
    FR_AVAILABLE = False
    logger.warning("⚠️  face_recognition not installed. Face matching disabled.")


def extract_face_encoding(image_path: str):
    """
    Load an image from disk and return the 128-d face encoding (numpy array).
    Returns None if no face is found or library unavailable.
    """
    if not FR_AVAILABLE:
        return None
    try:
        image = face_recognition.load_image_file(image_path)
        encodings = face_recognition.face_encodings(image, num_jitters=2, model='cnn')
        if encodings:
            return encodings[0]
        logger.warning(f"No face found in {image_path}")
        return None
    except Exception as e:
        logger.error(f"Error extracting encoding from {image_path}: {e}")
        return None


def match_face_from_frame(frame_bgr, known_encodings: list, known_ids: list, threshold: float = 0.5):
    """
    Detect faces in an OpenCV BGR frame and match against known encodings.

    Returns list of dicts:
      { 'student_id': int, 'confidence': float, 'bbox': [top,right,bottom,left] }
    """
    if not FR_AVAILABLE or not known_encodings:
        return []

    try:
        import cv2
        # Convert BGR → RGB for face_recognition
        rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        # Downscale for speed (process at 1/2 size)
        small = cv2.resize(rgb_frame, (0, 0), fx=0.5, fy=0.5)
        locations = face_recognition.face_locations(small, model='cnn')
        if not locations:
            return []

        frame_encodings = face_recognition.face_encodings(small, locations, num_jitters=1)
        known_arr = np.array(known_encodings)

        results = []
        for enc, loc in zip(frame_encodings, locations):
            distances = face_recognition.face_distance(known_arr, enc)
            min_idx = int(np.argmin(distances))
            min_dist = float(distances[min_idx])

            if min_dist <= threshold:
                confidence = 1.0 - min_dist
                # Scale bbox back to original size
                top, right, bottom, left = [v * 2 for v in loc]
                results.append({
                    'student_id': known_ids[min_idx],
                    'confidence': confidence,
                    'bbox': [top, right, bottom, left]
                })

        return results
    except Exception as e:
        logger.error(f"Frame matching error: {e}")
        return []
