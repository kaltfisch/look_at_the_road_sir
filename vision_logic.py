import cv2
import mediapipe as mp
import numpy as np
import math
import time
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from mediapipe.tasks.python.vision import drawing_utils
from mediapipe.tasks.python.vision import drawing_styles

# --- VISUALIZATION HELPERS (Unchanged) ---
def draw_landmarks_on_image(rgb_image, detection_result):
    face_landmarks_list = detection_result.face_landmarks
    annotated_image = np.copy(rgb_image)
    for idx in range(len(face_landmarks_list)):
        face_landmarks = face_landmarks_list[idx]
        drawing_utils.draw_landmarks(
            image=annotated_image,
            landmark_list=face_landmarks,
            connections=vision.FaceLandmarksConnections.FACE_LANDMARKS_TESSELATION,
            landmark_drawing_spec=None,
            connection_drawing_spec=drawing_styles.get_default_face_mesh_tesselation_style())
        drawing_utils.draw_landmarks(
            image=annotated_image,
            landmark_list=face_landmarks,
            connections=vision.FaceLandmarksConnections.FACE_LANDMARKS_CONTOURS,
            landmark_drawing_spec=None,
            connection_drawing_spec=drawing_styles.get_default_face_mesh_contours_style())
    return annotated_image

# --- CORE LOGIC ---

class DistractionDetector:
    def __init__(self):
        self.BLINK_THRESH = 0.5
        self.LOOK_DOWN_THRESH = 0.6
        self.HEAD_YAW_THRESH = 20
        self.HEAD_PITCH_THRESH = 15
        
    def _get_euler_angles(self, matrix):
        r10 = matrix[4]
        r00 = matrix[0]
        r20 = matrix[8]
        r21 = matrix[9]
        r22 = matrix[10]
        yaw = math.degrees(math.atan2(r10, r00))
        pitch = math.degrees(math.atan2(-r20, math.sqrt(r21**2 + r22**2)))
        roll = math.degrees(math.atan2(r21, r22))
        return pitch, yaw, roll

    def analyze(self, detection_result):
        """Returns a string key representing the current state."""
        if not detection_result.face_blendshapes:
            return "safe"

        shapes = detection_result.face_blendshapes[0]
        matrix = detection_result.facial_transformation_matrixes[0]
        
        def get_score(name):
            return next((s.score for s in shapes if s.category_name == name), 0.0)

        eye_closed_score = (get_score('eyeBlinkLeft') + get_score('eyeBlinkRight')) / 2.0
        eye_down_score = (get_score('eyeLookDownLeft') + get_score('eyeLookDownRight')) / 2.0
        pitch, yaw, _ = self._get_euler_angles(matrix)

        # Logic Tree returning simple keys
        if eye_closed_score > self.BLINK_THRESH:
            return "eyes_closed"
        if abs(pitch) > self.HEAD_PITCH_THRESH and pitch < 0: 
            return "head_down"
        if abs(yaw) > self.HEAD_YAW_THRESH:
            return "head_sideways"
        if eye_down_score > self.LOOK_DOWN_THRESH:
            return "eyes_off_road"

        return "safe"


class SeverityManager:
    def __init__(self):
        # 1. Config: How many seconds of bad behavior triggers an alert?
        self.THRESHOLDS = {
            "eyes_off_road": 2.0,
            "eyes_closed": 5.0,
            "head_sideways": 9.0,
            "head_down": 2.0
        }
        
        # 2. State: Track accumulated time (the "Offense Dictionary")
        self.scores = {k: 0.0 for k in self.THRESHOLDS}
        self.last_time = time.time()
        self.RECOVERY_RATE = 1.0  # Seconds forgiven per second of safety

    def update(self, current_state):
        current_time = time.time()
        dt = current_time - self.last_time
        self.last_time = current_time
        
        max_severity_ratio = 0.0
        
        # Update the buckets
        for state in self.THRESHOLDS:
            if state == current_state:
                self.scores[state] += dt
            else:
                self.scores[state] = max(0, self.scores[state] - (dt * self.RECOVERY_RATE))
            
            # Calculate Severity (0.0 to 1.0+)
            ratio = self.scores[state] / self.THRESHOLDS[state]
            if ratio > max_severity_ratio:
                max_severity_ratio = ratio

        # Convert Ratio to Audio Level (1-4)
        # Level 1: >80% to limit (Warning)
        # Level 2: >100% (Alarm)
        # Level 3: >150% (Serious)
        # Level 4: >200% (Critical)
        audio_level = 0
        if max_severity_ratio > 2.0: audio_level = 4
        elif max_severity_ratio > 1.5: audio_level = 3
        elif max_severity_ratio > 1.0: audio_level = 2
        elif max_severity_ratio > 0.8: audio_level = 1
            
        return audio_level, max_severity_ratio, self.scores