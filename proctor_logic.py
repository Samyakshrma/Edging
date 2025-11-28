import cv2
import time
import requests
import threading
import os # <-- ADDED
import sys # <-- ADDED
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QImage

# --- Configuration ---
CLOUD_FUNCTION_URL = "http://20.57.11.23:8000/ingest-alert/"
API_KEY = "key"

MISSING_TIMEOUT_SECONDS = 5
MULTIPLE_ALERT_COOLDOWN = 5.0
NORMAL_RESET_COOLDOWN = 3.0

class VideoThread(QThread):
    # Signals to update the UI
    change_pixmap_signal = pyqtSignal(QImage)
    update_log_signal = pyqtSignal(str) # Log signal
    update_status_signal = pyqtSignal(str, str) 

    def __init__(self):
        super().__init__()
        self._run_flag = True
        self.input_source = 0
        self.is_file = False
        
        self.missing_start_time = None
        self.alert_sent_for_missing = False
        self.last_multiple_alert_time = 0.0
        self.normal_start_time = None

        # --- PYINSTALLER PATH RESOLUTION (CRITICAL FIX) ---
        # Determines the correct base path at runtime.
        if getattr(sys, 'frozen', False):
            # Running as bundled executable: use PyInstaller's temp path
            base_path = sys._MEIPASS
        else:
            # Running as a script: use the current file directory
            base_path = os.path.dirname(os.path.abspath(__file__))
            
        # Define the full, absolute path to the bundled Haar Cascade file
        cascade_filename = 'haarcascade_frontalface_default.xml'
        cascade_path = os.path.join(base_path, cascade_filename)
        # ----------------------------------------------------

        # Load Model
        try:
            # 1. Try loading from the official OpenCV data path first (good for scripts)
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + cascade_filename)
            
            # 2. If that fails (which it often does in bundled apps), load the file bundled by PyInstaller
            if self.face_cascade.empty():
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            
            if self.face_cascade.empty():
                 self.update_log_signal.emit("ERR: Final model load failed. Check bundle/path.")
            else:
                 self.update_log_signal.emit("LOG_START: Model loaded successfully.")
                 
        except Exception as e:
            self.update_log_signal.emit(f"ERR: Model initialization failed: {e}")


    def set_source(self, source):
        self.input_source = source
        self.is_file = isinstance(source, str)

    def run(self):
        cap = cv2.VideoCapture(self.input_source)
        if not cap.isOpened():
            self.update_log_signal.emit("ERR: Video source failed.") 
            return

        self.update_log_signal.emit(f"LOG_START: Processing initiated.")
        
        while self._run_flag:
            ret, frame = cap.read()
            if not ret:
                if self.is_file:
                    self.update_log_signal.emit("LOG: Video file ended.")
                    break
                else:
                    self.update_log_signal.emit("ERR: Failed to read frame.")
                    break

            # 1. Detection
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            face_count = len(faces)

            # 2. Logic (State Machine)
            alert_message = "Status: Normal"
            alert_color_qt = "green"
            cv_color = (0, 255, 0)

            if face_count == 0:
                alert_message = "ALERT: Student Missing"
                alert_color_qt = "orange"
                cv_color = (0, 255, 255)
                self.normal_start_time = None

                if self.missing_start_time is None:
                    self.update_log_signal.emit("LOG: Missing timer started.") 
                    self.missing_start_time = time.time()
                else:
                    elapsed = time.time() - self.missing_start_time
                    if elapsed > MISSING_TIMEOUT_SECONDS and not self.alert_sent_for_missing:
                        self.update_log_signal.emit("ALERT_SENT: Student Missing") 
                        self.send_alert_to_cloud("STUDENT_MISSING", frame)
                        self.alert_sent_for_missing = True

            elif face_count > 1:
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
                if self.normal_start_time is None:
                    self.normal_start_time = time.time()
                
                if (time.time() - self.normal_start_time) > NORMAL_RESET_COOLDOWN:
                    if self.missing_start_time is not None:
                        self.update_log_signal.emit("LOG: Alert state reset.") 
                    self.missing_start_time = None
                    self.alert_sent_for_missing = False

            # 3. Draw & Convert for UI
            self.update_status_signal.emit(alert_message, alert_color_qt)
            
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x+w, y+h), cv_color, 2)

            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            convert_to_Qt_format = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            
            self.change_pixmap_signal.emit(convert_to_Qt_format)

            if self.is_file:
                time.sleep(0.03)

        cap.release()
        self.update_log_signal.emit("LOG_STOP: Processing finished.")

    def send_alert_to_cloud(self, alert_type, frame):
        threading.Thread(target=self._upload_task, args=(alert_type, frame)).start()

    def _upload_task(self, alert_type, frame):
        try:
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret: return
            files = {'image': ('incident.jpg', buffer.tobytes(), 'image/jpeg')}
            payload = {'alert_type': alert_type, 'timestamp': time.time()}
            headers = {'X-API-Key': API_KEY}
            requests.post(CLOUD_FUNCTION_URL, files=files, data=payload, headers=headers, timeout=5)
            self.update_log_signal.emit(f"UPLOAD_SUCCESS: Alert ({alert_type})") 
        except Exception as e:
            self.update_log_signal.emit(f"UPLOAD_FAIL: {alert_type} ({str(e)[:20]}...)") 

    def stop(self):
        self._run_flag = False
        self.wait()