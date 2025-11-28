

# **Edge Proctoring System – Desktop Client**

The **Edge Proctoring System** is a Python-based desktop application built with **PyQt6**, **OpenCV**, and **multithreading**. It performs real-time proctoring at the **edge** (user's machine) to detect events like student absence or multiple people appearing in the frame.
Instead of streaming video to the cloud, it sends **lightweight alerts** to an API endpoint—ideal for bandwidth-efficient edge–cloud integration.

---

## **1. Architecture Overview**

The application uses a **Producer–Consumer pattern** with **multithreading** to keep the UI responsive while heavy computer vision runs in the background.

### **Components**

| Component                 | File               | Responsibility                                                                                                          |
| ------------------------- | ------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| **UI / Main Thread**      | `main.py`          | PyQt6 interface, windows, buttons, logs. Receives frames & alerts via signals.                                          |
| **Logic / Worker Thread** | `proctor_logic.py` | Core state machine, OpenCV face detection, alert logic, cloud API communication. Runs continuously without blocking UI. |

---

## **2. Core Features**

* **Edge Processing**
  All face detection runs locally using OpenCV—no video uploaded to the cloud.

* **Robust State Machine**

  * Logs "Student Missing" only after **5 seconds** of absence.
  * Requires **3 seconds of normal behavior** to clear an alert.
  * Prevents noisy or rapid alerts.

* **Webcam Support**
  Start/Stop controls for live camera analysis.

* **Video Demo Mode**
  Upload `.mp4`, `.avi`, `.mov`, `.webm` for offline simulation and demos.

* **Responsive UI**
  Video feed scales smoothly with window size.

* **Clean Logging**
  Color-coded logs with timestamps for every event (alerts, uploads, errors).

---

## **3. Setup & Installation**

### **Requirements**

* Python **3.8+**
* OS: Windows / macOS / Linux

### **Install Dependencies**

```
pip install -r requirements.txt
```

---

## **4. Building a Standalone Executable**

To generate a **single, distributable desktop application** (`.exe`, `.app`, etc.), we use **PyInstaller**.

### **Step 1 — Install PyInstaller**

```
pip install pyinstaller
```

### **Step 2 — Ensure All Required Files Are Present**

```
main.py
proctor_logic.py
proctor_app.spec
requirements.txt
haarcascade_frontalface_default.xml
```

### **Step 3 — Build Using the .spec File**

Do **not** use `--add-data` (resources are already defined in the `.spec`).

Run:

```
pyinstaller proctor_app.spec
```

### **Step 4 — Locate the Executable**

Final application output:

```
dist/EdgeProctor/
```

You can zip this folder and distribute it directly.

---

## **5. Troubleshooting (Executable Build)**

| Symptom                                         | Cause                                 | Solution                                                                                       |
| ----------------------------------------------- | ------------------------------------- | ---------------------------------------------------------------------------------------------- |
| **App closes immediately after starting video** | Cascade file not found at runtime     | Ensure `proctor_logic.py` uses `sys._MEIPASS` to load bundled XML. Rebuild after code changes. |
| **Video slow / system laggy**                   | Wrong camera index or CPU load        | Check `cv2.VideoCapture()` index. Close heavy apps before running.                             |
| **PyInstaller ValueError during build**         | Used `--add-data` while using `.spec` | Remove command-line flags; define all files in `datas` inside `proctor_app.spec`.              |

---

## **6. Project Structure**

```
EdgeProctor/
│
├── main.py
├── proctor_logic.py
├── proctor_app.spec
├── requirements.txt
├── haarcascade_frontalface_default.xml
└── README.md
```

---

## **7. Summary**

This Edge Proctoring System showcases:

* Edge–Cloud hybrid architecture
* Local computer vision processing
* Multithreaded PyQt6 desktop engineering
* Lightweight alert-based communication

