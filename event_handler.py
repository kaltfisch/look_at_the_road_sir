import cv2
import mediapipe as mp
import time
from freewili import FreeWili
from freewili.framing import ResponseFrame
from freewili.types import EventType, EventDataType

# Import your CV Logic
from vision_logic import DistractionDetector, SeverityManager, draw_landmarks_on_image
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# --- CONFIG ---
# Use titles as keys so we don't rely on hardware index slots
# AUDIO_FILES = {
#     "level_one": "alert_lv_one.wav",
#     "level_two": "alert_lv_two.wav",
#     "level_three": "alert_lv_three.wav",
#     "level_four": "alert_lv_four.wav",
# }

# stub audio
fw = FreeWili.find_first().expect("Failed to find FreeWili")
AUDIO_FILES = {
    "level_one": fw.play_audio_asset(0),
    "level_two": fw.play_audio_asset(2),
    "level_three": fw.play_audio_asset(3),
    "level_four": fw.play_audio_asset(4),
}
LEVEL_TO_TITLE = {
    1: "level_one",
    2: "level_two",
    3: "level_three",
    4: "level_four",
}

# Map numeric severity levels to the above titles so existing logic can remain
# LEVEL_TO_TITLE = {
#     4: "level_one",
#     5: "level_two",
#     6: "level_three",
#     7: "level_four",
# }

# --- HELPERS ---
def play_onboard(fw: FreeWili, level: int | str) -> None:
    # Accept either a numeric level (legacy) or a title string
    title = None
    if isinstance(level, int):
        title = LEVEL_TO_TITLE.get(level)
    elif isinstance(level, str):
        title = level

    if not title:
        return

    filename = AUDIO_FILES.get(title)
    if not filename:
        return

    try:
        print(f"Playing Audio '{title}': {filename}")
        fw.play_audio(filename).expect(f"Failed to play {filename}")
    except Exception as e:
        print(f"Audio playback error: {e}")

def event_handler(event_type: EventType, frame: ResponseFrame, data: EventDataType) -> None:
    # Keep your existing event handlers (Buttons, Battery, etc.)
    # We REMOVED the IR logic since CV is handling distraction now.
    pass 

# --- MAIN PROGRAM ---

# 1. Setup FreeWili
fw = FreeWili.find_first().expect("Failed to find FreeWili")

# 2. Setup MediaPipe
base_options = python.BaseOptions(model_asset_path='face_landmarker_v2_with_blendshapes.task')
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    output_face_blendshapes=True,
    output_facial_transformation_matrixes=True,
    num_faces=1
)
landmarker = vision.FaceLandmarker.create_from_options(options)

# 3. Setup Logic Engines
detector = DistractionDetector()
manager = SeverityManager()

# 4. Setup Camera
cap = cv2.VideoCapture(0) 

with fw:
    print(f"Connected to FreeWili {fw}")
    fw.set_event_callback(event_handler)
    # Enable other events if needed...
    fw.enable_button_events(True, 33)

    print("Starting Driver Safety System...")
    
    current_audio_level = 0
    last_level_change_time = 0
    LEVEL_DECREASE_TIMEOUT = 5.0  # Allow level to decrease after this many seconds of no distraction

    try:
        while True:
            # A. Handle Hardware Events (Buttons, etc.)
            fw.process_events()

            # B. Handle Vision
            ret, frame = cap.read()
            if not ret: continue

            # Convert to MediaPipe Image
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            
            # Detect
            detection_result = landmarker.detect(mp_image)
            
            # Analyze Distraction
            state_key = detector.analyze(detection_result)
            current_level, severity_ratio, scores = manager.update(state_key)
            
            # C. Trigger Audio Logic
            # Play audio only when level increases
            now = time.time()
            if current_level > current_audio_level:
                play_onboard(fw, current_level)
                last_level_change_time = now
                current_audio_level = current_level
            elif current_level == 0:
                current_audio_level = 0
            elif current_audio_level > 0 and (now - last_level_change_time > LEVEL_DECREASE_TIMEOUT):
                # Audio level decreases after timeout with no new distraction detected
                current_audio_level = max(0, current_audio_level - 1)
                last_level_change_time = now

            # D. Visualization (Optional - Comment out for headless Pi)
            annotated_image = draw_landmarks_on_image(rgb_frame, detection_result)
            
            # Draw Severity Bar
            h, w, _ = annotated_image.shape
            bar_width = int(min(severity_ratio, 1.0) * w)
            color = (0, 255, 0)
            if current_level >= 2: color = (255, 0, 0) # Red
            elif current_level == 1: color = (255, 255, 0) # Yellow
            
            cv2.rectangle(annotated_image, (0, 0), (bar_width, 20), color, -1)
            cv2.putText(annotated_image, f"State: {state_key} | Lvl: {current_level} | Audio Lvl: {current_audio_level}", (10, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            cv2.imshow("Driver Monitor", cv2.cvtColor(annotated_image, cv2.COLOR_RGB2BGR))
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except KeyboardInterrupt:
        print("Stopping...")

    cap.release()
    cv2.destroyAllWindows()
    print("Exiting.")