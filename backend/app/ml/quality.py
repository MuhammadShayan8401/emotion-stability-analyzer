"""Frame/face quality gate.

Expression models are only meaningful on a reasonably frontal, sharp, well-exposed face. Instead of returning a
confident-looking guess for a bad frame, we skip it and tell the user what to fix. Thresholds are settings
(see config.py) because they depend on your cameras; tune them with scripts/evaluate_models.py.

YuNet landmark order: right eye, left eye, nose tip, right mouth corner, left mouth corner (image coordinates).
"""
import cv2
import numpy as np

REASONS = ("no_face", "too_small", "turned_away", "low_light", "overexposed", "blurry")


def face_quality(gray_crop: np.ndarray, landmarks: np.ndarray) -> dict:
    """Scale-normalised measurements for one face. gray_crop: 8-bit grayscale crop of the face box."""
    c = cv2.resize(gray_crop, (96, 96), interpolation=cv2.INTER_AREA)
    eye = float(np.linalg.norm(landmarks[0] - landmarks[1])) or 1e-6
    yaw = float((landmarks[2, 0] - (landmarks[0, 0] + landmarks[1, 0]) / 2.0) / eye)  # ~0 frontal, +-0.5 = strongly turned
    # roll = tilt of the eye line, degrees
    d = landmarks[1] - landmarks[0]
    roll = float(np.degrees(np.arctan2(d[1], d[0])))
    contrast = float(c.std())
    return {
        # Laplacian variance divided by contrast^2: a blur measure that does not drop just because the room is dim
        "sharpness": float(cv2.Laplacian(c, cv2.CV_64F).var() / (contrast**2 + 1e-6)),
        "brightness": float(c.mean()),
        "contrast": contrast,
        "yaw": yaw,
        "roll": roll,
    }


def quality_reason(q: dict, s) -> str | None:
    """First problem found, or None when the face is usable. s = Settings."""
    if abs(q["yaw"]) > s.max_yaw:
        return "turned_away"
    if q["brightness"] < s.min_brightness or q["contrast"] < s.min_contrast:
        return "low_light"
    if q["brightness"] > s.max_brightness:
        return "overexposed"
    if q["sharpness"] < s.min_sharpness:
        return "blurry"
    return None
