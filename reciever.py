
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
cap = cv2.VideoCapture(VIDEO_SOURCE)

# Wait a moment for connection
time.sleep(2)

if not cap.isOpened():
    print("❌ ERROR: Could not connect to Pi! Check if the Pi command is running.")
    exit()

print("✅ VIDEO CONNECTED! Press 'q' to quit.")