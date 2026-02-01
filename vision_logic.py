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
        # Handle both 4x4 matrix (16 elements) and 4-element arrays
        if len(matrix) == 16:
            # Flattened 4x4 rotation matrix
            r00, r01, r02 = matrix[0], matrix[1], matrix[2]
            r10, r11, r12 = matrix[4], matrix[5], matrix[6]
            r20, r21, r22 = matrix[8], matrix[9], matrix[10]
        elif len(matrix) == 4:
            # If it's a 4-element array, assume it's a quaternion or return defaults
            # For now, return neutral angles (safe state)
            return 0.0, 0.0, 0.0
        else:
            # Unknown format, return neutral angles
            return 0.0, 0.0, 0.0
        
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
            "eyes_closed": 4.0,
            "head_sideways": 9.0,
            "head_down": 2.0,
            # If the face is not detected (after it has been seen once), consider it a distraction
            "non_detected": 4.0
        }
        
        # 2. State: Track accumulated time (the "Offense Dictionary")
        self.scores = {k: 0.0 for k in self.THRESHOLDS}
        self.last_time = time.time()
        self.RECOVERY_RATE = 1.0  # Seconds forgiven per second of safety
        # Only start tracking `non_detected` after the face has been seen at least once
        self.face_seen_once = False

    def update(self, current_state, face_detected=False):
        current_time = time.time()
        dt = current_time - self.last_time
        self.last_time = current_time
        
        max_severity_ratio = 0.0
        
        # Mark that we've seen a face at least once
        if face_detected:
            self.face_seen_once = True

        # Update the buckets
        for state in self.THRESHOLDS:
            if state == current_state:
                # Only accumulate `non_detected` after the face has been seen once
                if state == "non_detected" and not self.face_seen_once:
                    # ignore as if safe (do not accumulate)
                    pass
                else:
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


def process_stream(capture, landmarker, detector, manager, on_alert=None, display=True):
    """Process a video stream (cv2.VideoCapture-like) using the provided
    MediaPipe `landmarker`, `detector` and `manager`.

    - `capture` should implement `.read()` and `.isOpened()` like OpenCV VideoCapture.
    - `on_alert(level)` will be called when an audio level > 0 is produced.
    - If `display` is True, an annotated window will be shown.
    """
    import cv2
    import mediapipe as mp

    if not hasattr(capture, "isOpened") or not capture.isOpened():
        raise ValueError("capture is not opened or invalid")

    last_audio_level = 0
    last_audio_time = 0
    AUDIO_COOLDOWN = 3.0

    try:
        while True:
            ret, frame = capture.read()
            if not ret:
                # small sleep to avoid busy-loop on failing streams
                time.sleep(0.05)
                continue

            # Convert to MediaPipe Image
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            # Detect
            detection_result = landmarker.detect(mp_image)

            # Analyze and update severity
            state_key = detector.analyze(detection_result)
            # Consider face detected if any landmarks exist
            face_detected = bool(detection_result.face_landmarks)
            current_level, severity_ratio, scores = manager.update(state_key, face_detected)

            # Trigger alert handler
            if current_level > 0:
                now = time.time()
                if current_level > last_audio_level or (now - last_audio_time > AUDIO_COOLDOWN):
                    if callable(on_alert):
                        try:
                            on_alert(current_level)
                        except Exception:
                            pass
                    last_audio_time = now
                    last_audio_level = current_level
            else:
                last_audio_level = 0

            # Visualization
            if display:
                annotated_image = draw_landmarks_on_image(rgb_frame, detection_result)
                h, w, _ = annotated_image.shape
                bar_width = int(min(severity_ratio, 1.0) * w)
                color = (0, 255, 0)
                if current_level >= 2:
                    color = (255, 0, 0)
                elif current_level == 1:
                    color = (255, 255, 0)

                cv2.rectangle(annotated_image, (0, 0), (bar_width, 20), color, -1)
                cv2.putText(annotated_image, f"State: {state_key} | Lvl: {current_level}", (10, 50), 
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

                cv2.imshow("Driver Monitor", cv2.cvtColor(annotated_image, cv2.COLOR_RGB2BGR))
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    except KeyboardInterrupt:
        pass
    finally:
        try:
            capture.release()
        except Exception:
            pass
        if display:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass