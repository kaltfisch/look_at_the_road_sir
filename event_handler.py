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
AUDIO_FILES = {
    1: "alert_lv_one.wav",
    2: "alert_lv_two.wav",
    3: "alert_lv_three.wav",
    4: "alert_lv_four.wav"
}

# --- HELPERS ---
def play_onboard(fw: FreeWili, level: int) -> None:
    if level in AUDIO_FILES:
        filename = AUDIO_FILES[level]
        try:
            print(f"Playing Audio Level {level}: {filename}")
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
    
    last_audio_level = 0
    last_audio_time = 0
    AUDIO_COOLDOWN = 3.0 # Don't spam the speaker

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
            # Only play if level is dangerous (>0) AND (level increased OR enough time passed)
            if current_level > 0:
                now = time.time()
                if current_level > last_audio_level or (now - last_audio_time > AUDIO_COOLDOWN):
                    play_onboard(fw, current_level)
                    last_audio_time = now
                    last_audio_level = current_level
            elif current_level == 0:
                last_audio_level = 0

            # D. Visualization (Optional - Comment out for headless Pi)
            annotated_image = draw_landmarks_on_image(rgb_frame, detection_result)
            
            # Draw Severity Bar
            h, w, _ = annotated_image.shape
            bar_width = int(min(severity_ratio, 1.0) * w)
            color = (0, 255, 0)
            if current_level >= 2: color = (255, 0, 0) # Red
            elif current_level == 1: color = (255, 255, 0) # Yellow
            
            cv2.rectangle(annotated_image, (0, 0), (bar_width, 20), color, -1)
            cv2.putText(annotated_image, f"State: {state_key} | Lvl: {current_level}", (10, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            cv2.imshow("Driver Monitor", cv2.cvtColor(annotated_image, cv2.COLOR_RGB2BGR))
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except KeyboardInterrupt:
        print("Stopping...")

    cap.release()
    cv2.destroyAllWindows()
    print("Exiting.")