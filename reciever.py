import cv2
import mediapipe as mp
import time
import math
import serial
import sys

# --- CONFIGURATION ---
# Use the IP that worked for you!
VIDEO_SOURCE = "tcp://192.168.137.179:5000" 
ALARM_PORT = 'COM3' 
BAUD_RATE = 9600

# --- SETUP SERIAL ALARM ---
ser = None
try:
    ser = serial.Serial(ALARM_PORT, BAUD_RATE, timeout=1)
    print(f"✅ Connected to Alarm Box on {ALARM_PORT}")
except Exception as e:
    print(f"⚠️ Alarm Box not found ({e}). Running in Vision-Only Mode.")

# --- MEDIAPIPE SETUP ---
print("Loading AI Models...")
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

def calculate_ear(landmarks, indices):
    v1 = math.dist(landmarks[indices[1]], landmarks[indices[5]])
    v2 = math.dist(landmarks[indices[2]], landmarks[indices[4]])
    h = math.dist(landmarks[indices[0]], landmarks[indices[3]])
    return (v1 + v2) / (2.0 * h)

LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]
EAR_THRESHOLD = 0.25
DISTRACTION_TIME = 2.0

# --- MAIN LOOP ---
print(f"🔄 Connecting to Pi at {VIDEO_SOURCE}...")

# We wrap the whole thing in a Try/Except to catch crashes
try:
    cap = cv2.VideoCapture(VIDEO_SOURCE)
    
    # Wait for connection to stabilize
    time.sleep(1)

    if not cap.isOpened():
        print("❌ ERROR: Could not open video stream.")
        print("   1. Check if Pi is running the 'rpicam-vid' command.")
        print("   2. Check if the IP address matches the Pi.")
    else:
        print("✅ VIDEO CONNECTED! A window should pop up now.")
        print("   (If you don't see it, look for a Python icon in your taskbar)")
    
    eyes_closed_start_time = None
    alarm_active = False

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            print("⚠️ Frame Read Failed. Stream ended or connection lost.")
            break

        # Flip and Process
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = face_mesh.process(rgb_frame)
        
        h, w, _ = frame.shape
        eyes_open = True 

        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                landmarks = [(lm.x * w, lm.y * h) for lm in face_landmarks.landmark]
                left_ear = calculate_ear(landmarks, LEFT_EYE)
                right_ear = calculate_ear(landmarks, RIGHT_EYE)
                avg_ear = (left_ear + right_ear) / 2.0

                # Draw Eyes
                for i in LEFT_EYE + RIGHT_EYE:
                    cv2.circle(frame, (int(landmarks[i][0]), int(landmarks[i][1])), 2, (0, 255, 0), -1)

                if avg_ear < EAR_THRESHOLD:
                    eyes_open = False
                    cv2.putText(frame, f"CLOSED: {avg_ear:.2f}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                else:
                    cv2.putText(frame, f"Open: {avg_ear:.2f}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        # --- ALARM LOGIC ---
        if eyes_open:
            eyes_closed_start_time = None
            if alarm_active:
                try: 
                    if ser: ser.write(b"STOP\n")
                except: pass
                alarm_active = False
            cv2.putText(frame, "SAFE", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        else:
            if eyes_closed_start_time is None:
                eyes_closed_start_time = time.time()
            
            if (time.time() - eyes_closed_start_time) > DISTRACTION_TIME:
                if not alarm_active:
                    print("DANGER - ALARM!")
                    try:
                        if ser: ser.write(b"START\n")
                    except: pass
                    alarm_active = True
                cv2.putText(frame, "WAKE UP!!", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            else:
                cv2.putText(frame, "WARNING...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 165, 255), 2)

        cv2.imshow("Driver Monitor", frame)
        if cv2.waitKey(1) == ord('q'):
            print("User pressed 'q'. Exiting...")
            break

except Exception as e:
    print("\n❌ CRASH REPORT:")
    print(f"The program crashed because: {e}")
    import traceback
    traceback.print_exc()

finally:
    if 'cap' in locals() and cap is not None:
        cap.release()
    cv2.destroyAllWindows()
    print("\nProgram Finished.")
    input("Press Enter to close this window...")