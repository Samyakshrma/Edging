# main.py
import sys
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QTextEdit, 
                             QFileDialog, QSizePolicy) # Added QSizePolicy
from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QImage, QPixmap, QFont

from proctor_logic import VideoThread

class ProctorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Edge Proctoring System")
        self.setGeometry(100, 100, 1150, 720) 
        self.setStyleSheet("background-color: #1e1e2e; color: #cdd6f4;")

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout()
        main_widget.setLayout(main_layout)

        # --- Left Side: Video Feed ---
        video_container = QWidget()
        # Make the video container expand to fill available space
        video_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        video_layout = QVBoxLayout()
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_container.setLayout(video_layout)
        
        # STATUS BAR
        self.status_label = QLabel("Status: Idle")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFixedHeight(50)
        self.status_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        # REMOVED: setFixedSize. Now it automatically fills the width of the container.
        self.status_label.setStyleSheet("background-color: #313244; border-radius: 5px;")

        # CAMERA OUTPUT
        self.image_label = QLabel(self)
        # REMOVED: setFixedSize(800, 600)
        self.image_label.setMinimumSize(640, 480) # Don't shrink smaller than this
        self.image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.image_label.setStyleSheet("background-color: black; border: 2px solid #45475a;")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setText("Camera Inactive")
        
        video_layout.addWidget(self.status_label)
        video_layout.addWidget(self.image_label)
        # No stretch needed here anymore, the Expanding policy handles it
        
        main_layout.addWidget(video_container)

        # --- Right Side: Controls ---
        controls_container = QWidget()
        # Keep the sidebar fixed width, so it doesn't get weirdly wide
        controls_container.setFixedWidth(300)
        controls_layout = QVBoxLayout()
        controls_container.setLayout(controls_layout)

        btn_style = """
            QPushButton {
                background-color: #89b4fa; color: #1e1e2e; 
                font-weight: bold; padding: 12px; border-radius: 6px; font-size: 14px;
            }
            QPushButton:hover { background-color: #b4befe; }
        """
        
        self.btn_start_cam = QPushButton("Start Webcam")
        self.btn_start_cam.setStyleSheet(btn_style)
        self.btn_start_cam.clicked.connect(self.start_webcam)

        self.btn_upload = QPushButton("Upload Video Demo")
        self.btn_upload.setStyleSheet(btn_style.replace("#89b4fa", "#f9e2af")) 
        self.btn_upload.clicked.connect(self.upload_video)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setStyleSheet(btn_style.replace("#89b4fa", "#f38ba8")) 
        self.btn_stop.clicked.connect(self.stop_process)
        self.btn_stop.setEnabled(False)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setStyleSheet("""
            background-color: #11111b; 
            color: #cdd6f4; 
            font-family: 'Consolas', 'Courier New', monospace; 
            font-size: 10pt; 
            border: 1px solid #45475a;
            padding: 5px;
        """)
        self.log_box.setPlaceholderText("System logs will appear here...")

        controls_layout.addWidget(QLabel("Controls"))
        controls_layout.addWidget(self.btn_start_cam)
        controls_layout.addWidget(self.btn_upload)
        controls_layout.addWidget(self.btn_stop)
        controls_layout.addSpacing(15)
        controls_layout.addWidget(QLabel("System Logs"))
        controls_layout.addWidget(self.log_box)

        main_layout.addWidget(controls_container)

        self.thread = None

    def start_webcam(self):
        self.start_thread(source=0)

    def upload_video(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Open Video", "", "Video Files (*.mp4 *.avi *.mov *.webm)")
        if file_name:
            self.start_thread(source=file_name)

    def start_thread(self, source):
        if self.thread is not None:
            self.thread.stop()
        
        self.image_label.setText("Initializing...")
        self.log_box.append(f"LOG: Source selected")
        
        self.thread = VideoThread()
        self.thread.set_source(source)
        self.thread.change_pixmap_signal.connect(self.update_image)
        self.thread.update_log_signal.connect(self.update_log)
        self.thread.update_status_signal.connect(self.update_status)
        self.thread.start()

        self.btn_start_cam.setEnabled(False)
        self.btn_upload.setEnabled(False)
        self.btn_stop.setEnabled(True)

    def stop_process(self):
        if self.thread:
            try:
                self.thread.change_pixmap_signal.disconnect()
            except Exception:
                pass 

            self.thread.stop()
            self.thread.wait() 
            self.thread = None
        
        self.image_label.clear()
        self.image_label.setText("Camera Inactive")
        
        self.status_label.setText("Status: Idle")
        self.status_label.setStyleSheet("background-color: #313244; border-radius: 5px;")
        self.log_box.append("LOG: Stopped.")
        
        self.btn_start_cam.setEnabled(True)
        self.btn_upload.setEnabled(True)
        self.btn_stop.setEnabled(False)

    @pyqtSlot(QImage)
    def update_image(self, qt_img):
        # Convert QImage to QPixmap
        pixmap = QPixmap.fromImage(qt_img)
        
        # DYNAMIC RESIZING LOGIC:
        # Scale the pixmap to fit the CURRENT size of the label.
        # KeepAspectRatio ensures the video doesn't look stretched or squished.
        # transformMode=SmoothTransformation makes it look good even when shrunk.
        scaled_pixmap = pixmap.scaled(
            self.image_label.size(), 
            Qt.AspectRatioMode.KeepAspectRatio, 
            Qt.TransformationMode.SmoothTransformation
        )
        
        self.image_label.setPixmap(scaled_pixmap)

    @pyqtSlot(str)
    def update_log(self, text):
        timestamp = datetime.now().strftime("%H:%M:%S")
        color = "#cdd6f4" 
        weight = "normal"
        
        if text.startswith("ERR") or text.startswith("UPLOAD_FAIL"):
            color = "#f38ba8"
            weight = "bold"
        elif text.startswith("UPLOAD_SUCCESS"):
            color = "#a6e3a1"
            weight = "bold"
        elif text.startswith("ALERT_SENT"):
            color = "#fab387"
            weight = "bold"
        elif text.startswith("LOG_START") or text.startswith("LOG_STOP"):
            color = "#89b4fa"
            weight = "bold"
        elif "timer started" in text:
            color = "#f9e2af"
        
        html_text = (
            f'<span style="color: #6c7086;">[{timestamp}]</span> '
            f'<span style="color: {color}; font-weight: {weight};">{text}</span>'
        )

        self.log_box.append(html_text)
        sb = self.log_box.verticalScrollBar()
        sb.setValue(sb.maximum())

    @pyqtSlot(str, str)
    def update_status(self, text, color_name):
        colors = {"green": "#a6e3a1", "orange": "#fab387", "red": "#f38ba8"}
        hex_color = colors.get(color_name, "#cdd6f4")
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"background-color: {hex_color}; color: #1e1e2e; border-radius: 5px;")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ProctorApp()
    window.show()
    sys.exit(app.exec())