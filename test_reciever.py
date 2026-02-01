
import cv2
import mediapipe as mp
import time
import math
import serial  # For the alarm box

# --- CONFIGURATION ---
# We use the hostname since SSH worked with it!
VIDEO_SOURCE = "tcp://raspberrypi.local:5000" 

# ALARM BOX SETTINGS (Ask teammate for COM Port!)
ALARM_PORT = 'COM3'  # <--- CHANGE THIS IF NEEDED
BAUD_RATE = 9600

# --- SETUP SERIAL ALARM ---
ser = None
try:
    ser = serial.Serial(ALARM_PORT, BAUD_RATE, timeout=1)
    print(f"✅ Connected to Alarm Box on {ALARM_PORT}")
except:
    print(f"⚠️ Alarm Box not found on {ALARM_PORT} - Running in Vision-Only Mode")



# --- MAIN LOOP ---
print(f"Connecting to Pi Camera at {VIDEO_SOURCE}...")
# Prefer local webcam if available (Lenovo Ideapad built-in), otherwise use configured VIDEO_SOURCE.
print("Checking local webcam (index 0)...")
local_cap = cv2.VideoCapture(0)
time.sleep(1)
if local_cap.isOpened():
    print("✅ Local webcam found — using it as video source.")
    cap = local_cap
else:
    print(f"❌ Local webcam not available — falling back to {VIDEO_SOURCE}")
    cap = cv2.VideoCapture(VIDEO_SOURCE)

# Wait a moment for connection
time.sleep(2)

if not cap.isOpened():
    print("❌ ERROR: Could not connect to Pi! Check if the Pi command is running.")
    exit()

print("✅ VIDEO CONNECTED! Press 'q' to quit.")

# --- Integrate with vision_logic processing helper ---
from vision_logic import DistractionDetector, SeverityManager, process_stream
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Create MediaPipe landmarker (requires model file present)
base_options = python.BaseOptions(model_asset_path='face_landmarker_v2_with_blendshapes.task')
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    output_face_blendshapes=True,
    output_facial_transformation_matrixes=True,
    num_faces=1
)
landmarker = vision.FaceLandmarker.create_from_options(options)

detector = DistractionDetector()
manager = SeverityManager()

def on_alert(level: int):
    print(f"ALERT level: {level}")
    if ser is not None:
        try:
            ser.write(f"{level}\n".encode())
        except Exception as e:
            print(f"Serial write failed: {e}")

# Start processing the chosen capture
process_stream(cap, landmarker, detector, manager, on_alert=on_alert, display=True)