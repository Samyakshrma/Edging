# proctor_logic.py
import cv2
import time
import requests
import threading
import os
import sys
import json
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QImage

# --- Configuration ---
CLOUD_BASE_URL = "http://localhost:8000"
API_KEY = "key"

MISSING_TIMEOUT_SECONDS = 5
MULTIPLE_ALERT_COOLDOWN = 5.0
NORMAL_RESET_COOLDOWN = 3.0
HEARTBEAT_INTERVAL = 10.0 # Send stats every 10 seconds

class VideoThread(QThread):
    change_pixmap_signal = pyqtSignal(QImage)
    update_log_signal = pyqtSignal(str)
    update_status_signal = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self._run_flag = True
        self.input_source = 0
        self.is_file = False
        
        # Alert Logic State
        self.missing_start_time = None
        self.alert_sent_for_missing = False
        self.last_multiple_alert_time = 0.0
        self.normal_start_time = None
        
        # --- NEW: Heartbeat Counters ---
        self.hb_start_time = time.time()
        self.hb_frames_processed = 0
        self.hb_frames_discarded = 0
        self.hb_local_incidents = 0

        # --- PyInstaller Path Logic (Same as before) ---
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
        cascade_filename = 'haarcascade_frontalface_default.xml'
        cascade_path = os.path.join(base_path, cascade_filename)

        try:
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + cascade_filename)
            if self.face_cascade.empty():
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            if self.face_cascade.empty():
                 self.update_log_signal.emit("ERR: Model load failed.")
        except Exception as e:
            self.update_log_signal.emit(f"ERR: Init failed: {e}")

    def set_source(self, source):
        self.input_source = source
        self.is_file = isinstance(source, str)

    def run(self):
        cap = cv2.VideoCapture(self.input_source)
        if not cap.isOpened():
            self.update_log_signal.emit("ERR: Video source failed.") 
            return

        self.update_log_signal.emit(f"LOG_START: Processing initiated.")
        self.hb_start_time = time.time() # Reset timer on start

        while self._run_flag:
            ret, frame = cap.read()
            if not ret: break

            # 1. Update Counter
            self.hb_frames_processed += 1

            # 2. Detection
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            face_count = len(faces)

            # 3. Logic
            alert_message = "Status: Normal"
            alert_color_qt = "green"
            cv_color = (0, 255, 0)
            is_incident = False

            if face_count == 0:
                is_incident = True
                alert_message = "ALERT: Student Missing"
                alert_color_qt = "orange"
                cv_color = (0, 255, 255)
                self.normal_start_time = None

                if self.missing_start_time is None:
                    self.missing_start_time = time.time()
                else:
                    elapsed = time.time() - self.missing_start_time
                    if elapsed > MISSING_TIMEOUT_SECONDS and not self.alert_sent_for_missing:
                        self.update_log_signal.emit("ALERT_SENT: Student Missing") 
                        self.send_alert_to_cloud("STUDENT_MISSING", frame)
                        self.alert_sent_for_missing = True

            elif face_count > 1:
                is_incident = True
                alert_message = "ALERT: Multiple People"
                alert_color_qt = "red"
                cv_color = (0, 0, 255)
                self.normal_start_time = None
                self.missing_start_time = None 

                current_time = time.time()
                if (current_time - self.last_multiple_alert_time) > MULTIPLE_ALERT_COOLDOWN:
                    self.update_log_signal.emit("ALERT_SENT: Multiple People") 
                    self.send_alert_to_cloud("MULTIPLE_PEOPLE", frame)
                    self.last_multiple_alert_time = current_time

            else:
                # Normal case
                if self.normal_start_time is None:
                    self.normal_start_time = time.time()
                
                if (time.time() - self.normal_start_time) > NORMAL_RESET_COOLDOWN:
                    self.missing_start_time = None
                    self.alert_sent_for_missing = False

            # 4. Update Heartbeat Stats
            if is_incident:
                self.hb_local_incidents += 1
            else:
                self.hb_frames_discarded += 1

            # 5. Check Heartbeat Timer
            if (time.time() - self.hb_start_time) > HEARTBEAT_INTERVAL:
                self.send_heartbeat()

            # 6. Draw & Display
            self.update_status_signal.emit(alert_message, alert_color_qt)
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x+w, y+h), cv_color, 2)

            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            convert_to_Qt_format = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            self.change_pixmap_signal.emit(convert_to_Qt_format)

            if self.is_file: time.sleep(0.03)

        cap.release()
        self.update_log_signal.emit("LOG_STOP: Processing finished.")

    # --- Communication Methods ---
    def send_alert_to_cloud(self, alert_type, frame):
        threading.Thread(target=self._upload_alert_task, args=(alert_type, frame)).start()

    def _upload_alert_task(self, alert_type, frame):
        try:
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret: return
            files = {'image': ('incident.jpg', buffer.tobytes(), 'image/jpeg')}
            payload = {'alert_type': alert_type, 'timestamp': time.time()}
            headers = {'X-API-Key': API_KEY}
            requests.post(f"{CLOUD_BASE_URL}/ingest-alert/", files=files, data=payload, headers=headers, timeout=5)
            self.update_log_signal.emit(f"UPLOAD_SUCCESS: {alert_type}") 
        except Exception as e:
            self.update_log_signal.emit(f"UPLOAD_FAIL: {str(e)[:20]}") 

    def send_heartbeat(self):
        # Snapshot current stats
        data = {
            "device_id": "Edge_Cam_01", # You can make this dynamic if needed
            "duration": time.time() - self.hb_start_time,
            "frames_processed": self.hb_frames_processed,
            "frames_discarded": self.hb_frames_discarded,
            "local_incidents": self.hb_local_incidents
        }
        
        # Reset counters immediately for the next interval
        self.hb_start_time = time.time()
        self.hb_frames_processed = 0
        self.hb_frames_discarded = 0
        self.hb_local_incidents = 0
        
        # Send in background thread
        threading.Thread(target=self._upload_heartbeat_task, args=(data,)).start()

    def _upload_heartbeat_task(self, data):
        try:
            headers = {'X-API-Key': API_KEY, 'Content-Type': 'application/json'}
            requests.post(f"{CLOUD_BASE_URL}/ingest-heartbeat/", json=data, headers=headers, timeout=3)
            # Optional: Uncomment to debug heartbeat
            # self.update_log_signal.emit("LOG: Heartbeat sent.") 
        except Exception:
            pass # Fail silently for heartbeats to avoid log clutter

    def stop(self):
        self._run_flag = False
        self.wait()