# AI-Powered Smart Dustbin 🗑️🤖

A final year B.Tech project that revolutionizes waste management using Artificial Intelligence and IoT technology. This system uses a custom-trained **YOLOv11** model on a **Raspberry Pi 4** to identify and classify waste in real-time and automatically sorts it into four distinct compartments: **Plastic, Metal, Paper, and Glass**.

![Smart Dustbin Project](smartbinimg.jpg)

---

## 📖 Project Overview

Conventional waste management often fails due to improper segregation. This project provides an automated solution that ensures 100% accurate segregation at the source. Using **Computer Vision**, the bin identifies the material of the waste item and uses a **Servo-controlled mechanical guide** to direct the object into the appropriate bin.

The system is optimized for **Edge Computing**, ensuring low latency and high reliability even without constant cloud connectivity (except for the optional Roboflow API fallback).

## ✨ Key Features

- **Real-Time Waste Classification:** Uses a custom YOLOv11 model to detect and classify objects.
- **High-Performance Metrics:**
  - **95% Accuracy** across 4 waste categories.
  - **<2 seconds** recognition and sorting time.
- **Automatic Sorting System:** Dual-axis servo motor mechanism for precise sorting.
- **Smart Monitoring:**
  - **Ultrasonic Sensors (HC-SR04)** to monitor bin fill levels.
  - **IR Trigger:** Image capture is triggered only when an object is detected.
- **Remote Alerts:** Automatically sends **Email Notifications** to administrators when the bin reaches capacity.
- **Modern GUI:** Built with **Tkinter** for live camera feed, detection status, and system health monitoring.
- **Visual & Audio Feedback:** PWM-controlled Buzzer and LED system.

## 🛠️ Hardware Specifications

- **Microcontroller:** Raspberry Pi (3B+ or 4 recommended)
- **Vision:** Raspberry Pi Camera Module
- **Actuators:**
  - PCA9685 16-Channel PWM Servo Driver
  - MG996R/SG90 Servo Motors (4x)
- **Sensors:**
  - HC-SR04 Ultrasonic Sensors (4x - one for each compartment)
  - IR Proximity Sensor (Capture trigger)
- **Feedback:**
  - Active Buzzer (5V)
  - Color-coded LEDs (Red, Yellow, Blue, Green)
- **Power:** 5V/3A Dual Power Supply (One for Pi, one for Servos)

## 💻 Tech Stack

- **Languages:** Python 3
- **ML Frameworks:** YOLOv11 (Ultralytics), Roboflow Inference API
- **Libraries:**
  - **Computer Vision:** OpenCV, PIL
  - **Hardware Interfacing:** RPi.GPIO, Adafruit CircuitPython PCA9685/ServoKit
  - **GUI:** Tkinter
  - **Networking:** SMTP (Email alerts)

## 📂 Project Structure

- `main40.py`: System orchestrator; manages threads for sensors and GUI.
- `servo40.py`: The "Brain" - handles CV inference, camera capture, and servo logic.
- `us40.py`: Handles distance measurement, bin-full logic, and email alerts.
- `weights/`: Contains `fenv1.pt` (Trained YOLOv11 model weights).
- `smartbinimg.jpg`: Representative image of the hardware.

## 🚀 Setup & Installation

### 1. Enable Hardware Interfaces
Enable **I2C** and the **Camera** on your Raspberry Pi:
```bash
sudo raspi-config
# Navigate to Interfacing Options -> I2C and Camera -> Enable
```

### 2. Clone the Repository
```bash
git clone https://github.com/amg555/smart-dustbin.git
cd smart-dustbin
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configuration
**⚠️ Security Warning:** Before pushing to GitHub, ensure you remove your sensitive email credentials from `us40.py`. It is recommended to use environment variables or a `.env` file (which is ignored by Git).

### 5. Run the Project
```bash
python main40.py
```

## 🔌 Circuit Diagram Overview
- **Servos:** Pin 3, 7, 11, 15 on the PCA9685 Driver.
- **Ultrasonic Sensors:**
  - Bin 1: Trig 17, Echo 18
  - Bin 2: Trig 23, Echo 25
  - Bin 3: Trig 22, Echo 12
  - Bin 4: Trig 27, Echo 24
- **IR Sensor:** GPIO 6
- **Buzzer:** GPIO 14
- **LEDs:** GPIO 4 (Paper), 26 (Metal), 21 (Plastic), 15 (Glass)

## 🤝 Contribution
This was a team academic project. Feel free to fork and suggest improvements!

**Author:** [Amal George](https://amalgeorge.vercel.app/)
**,
