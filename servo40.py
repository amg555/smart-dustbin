import cv2
import tkinter as tk
from tkinter import Label, Button
from PIL import Image, ImageTk
from ultralytics import YOLO
from inference_sdk import InferenceHTTPClient
import numpy as np
import os
from picamera2 import Picamera2
import io
import RPi.GPIO as GPIO
import board
import busio
from adafruit_servokit import ServoKit
import time
import threading

# Initialize the Roboflow inference client (REPLACE WITH YOUR ACTUAL API KEY)
CLIENT = InferenceHTTPClient(
    api_url="https://detect.roboflow.com",
    api_key="your-api-key-here"
)

# LED GPIO pin definitions (will be passed from main.py to avoid conflicts)
LED_PINS = {
    1: 4,   # Paper - LED 1
    2: 26,  # Metal - LED 2
    3: 21,  # Plastic - LED 3
    4: 15   # Glass - LED 4
}

# IR Sensor GPIO pin
IR_PIN = 6

# Servo configuration
SERVO_CHANNELS = {
    1: 3,   # Motor 1 (Plastic)
    2: 7,   # Motor 2 (Metal)
    3: 15,  # Motor 3 (Paper)
    4: 11   # Motor 4 (Glass)
}

INITIAL_ANGLES = {
    1: 106,  # Motor 1
    2: 106,  # Motor 2
    3: 115,  # Motor 3
    4: 128   # Motor 4
}

MOVE_OFFSET = 20
BUZZER = 14

class ObjectDetectionApp:
    def __init__(self, window, led_control_callback, main_app=None):
        self.window = window
        self.window.title("Hybrid Waste Detection with IR Trigger")
        self.window.geometry("800x600")
        self.led_control_callback = led_control_callback
        self.main_app = main_app

        # Initialize Picamera2 with zoom
        self.camera = Picamera2()
        config = self.camera.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"})
        self.camera.configure(config)

        # Get the sensor's full resolution and apply zoom
        sensor_resolution = self.camera.sensor_resolution
        zoom_factor = 3.2
        width, height = sensor_resolution
        crop_width = int(width / zoom_factor)
        crop_height = int(height / zoom_factor)
        x = int((width - crop_width) / 2)
        y = int((height - crop_height) / 2)
        self.camera.set_controls({"ScalerCrop": (x, y, crop_width, crop_height)})

        self.camera.start()

        if not os.path.exists("weights/fenv1.pt"):
            raise FileNotFoundError("best.pt not found in current directory")
        self.model = YOLO("weights/fenv1.pt")

        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        GPIO.setup(IR_PIN, GPIO.IN)
        GPIO.setup(BUZZER, GPIO.OUT)
        GPIO.output(BUZZER, GPIO.LOW)

        i2c = busio.I2C(board.SCL, board.SDA)
        self.kit = ServoKit(channels=16, i2c=i2c)
        self.current_servo_positions = INITIAL_ANGLES.copy()
        for motor, channel in SERVO_CHANNELS.items():
            self.kit.servo[channel].angle = INITIAL_ANGLES[motor]
        time.sleep(0.5)

        self.opposite14_flag = 0
        self.opposite23_flag = 0
        self.object_detected = 0
        self.running = True
        self.last_detected_object = None
        self.buzzer_active = False

        self.canvas = Label(window)
        self.canvas.pack()

        self.btn_quit = Button(window, text="Quit", command=self.quit)
        self.btn_quit.pack(pady=10)

        self.result_label_yolo = Label(window, text="YOLO11: Detected Object: None", font=("Arial", 12))
        self.result_label_yolo.pack(pady=5)

        self.result_label_api = Label(window, text="Roboflow API: Detected Object: None", font=("Arial", 12))
        self.result_label_api.pack(pady=5)

        self.led_status_label = Label(window, text="LED Status: All Off", font=("Arial", 12))
        self.led_status_label.pack(pady=5)

        self.servo_status_label = Label(window, text="Servo Status: All at initial positions", font=("Arial", 12))
        self.servo_status_label.pack(pady=5)

        self.ir_status_label = Label(window, text="IR Status: Waiting for object", font=("Arial", 12))
        self.ir_status_label.pack(pady=5)

        threading.Thread(target=self.ir_detection_loop, daemon=True).start()

    def set_servo_angle(self, channel, angle):
        angle = max(0, min(180, angle))
        self.kit.servo[channel].angle = angle
        return angle

    def opposite14(self):
        if self.opposite14_flag == 0:
            self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], self.current_servo_positions[1] - MOVE_OFFSET)
            self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], self.current_servo_positions[4] - MOVE_OFFSET)
            self.opposite14_flag = 1
        elif self.opposite14_flag == 1:
            self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], self.current_servo_positions[1] + MOVE_OFFSET)
            self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], self.current_servo_positions[4] + MOVE_OFFSET)
            self.opposite14_flag = 0
        self.update_servo_status()

    def opposite23(self):
        if self.opposite23_flag == 0:
            self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], self.current_servo_positions[2] - MOVE_OFFSET)
            self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], self.current_servo_positions[3] - MOVE_OFFSET)
            self.opposite23_flag = 1
        elif self.opposite23_flag == 1:
            self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], self.current_servo_positions[2] + MOVE_OFFSET)
            self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], self.current_servo_positions[3] + MOVE_OFFSET)
            self.opposite23_flag = 0
        self.update_servo_status()

    def start_buzzer(self):
        self.buzzer_active = True
        GPIO.output(BUZZER, GPIO.HIGH)

    def stop_buzzer(self):
        self.buzzer_active = False
        GPIO.output(BUZZER, GPIO.LOW)

    def open_servo_1(self):
        self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], 22)
        self.opposite23()
        self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], self.current_servo_positions[4] + MOVE_OFFSET)
        time.sleep(2)
        self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], 50)
        time.sleep(0.4)
        self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], INITIAL_ANGLES[4] - MOVE_OFFSET)
        time.sleep(0.7)
        self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], INITIAL_ANGLES[4])
        time.sleep(0.7)
        self.opposite23()
        time.sleep(0.4)
        self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], INITIAL_ANGLES[1])
        self.object_detected = 0
        self.stop_buzzer()
        self.update_servo_status()

    def open_servo_2(self):
        self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], 22)
        self.opposite14()
        self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], self.current_servo_positions[3] + MOVE_OFFSET)
        time.sleep(2)
        self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], 50)
        time.sleep(0.4)
        self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], INITIAL_ANGLES[3] - MOVE_OFFSET)
        time.sleep(0.7)
        self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], INITIAL_ANGLES[3])
        time.sleep(0.7)
        self.opposite14()
        time.sleep(0.4)
        self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], INITIAL_ANGLES[2])
        self.object_detected = 0
        self.stop_buzzer()
        self.update_servo_status()

    def open_servo_3(self):
        self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], 22)
        self.opposite14()
        self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], self.current_servo_positions[2] + MOVE_OFFSET)
        time.sleep(2)
        self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], 50)
        time.sleep(0.4)
        self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], INITIAL_ANGLES[2] - MOVE_OFFSET)
        time.sleep(0.7)
        self.current_servo_positions[2] = self.set_servo_angle(SERVO_CHANNELS[2], INITIAL_ANGLES[2])
        time.sleep(0.7)
        self.opposite14()
        time.sleep(0.4)
        self.current_servo_positions[3] = self.set_servo_angle(SERVO_CHANNELS[3], INITIAL_ANGLES[3])
        self.object_detected = 0
        self.stop_buzzer()
        self.update_servo_status()

    def open_servo_4(self):
        self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], 22)
        self.opposite23()
        self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], self.current_servo_positions[1] + MOVE_OFFSET)
        time.sleep(2)
        self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], 50)
        time.sleep(0.4)
        self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], INITIAL_ANGLES[1] - MOVE_OFFSET)
        time.sleep(0.7)
        self.current_servo_positions[1] = self.set_servo_angle(SERVO_CHANNELS[1], INITIAL_ANGLES[1])
        time.sleep(0.7)
        self.opposite23()
        time.sleep(0.4)
        self.current_servo_positions[4] = self.set_servo_angle(SERVO_CHANNELS[4], INITIAL_ANGLES[4])
        self.object_detected = 0
        self.stop_buzzer()
        self.update_servo_status()

    def update_servo_status(self):
        status = "Servo Status: " + ", ".join([f"M{m}: {self.current_servo_positions[m]}°" for m in range(1, 5)])
        self.servo_status_label.config(text=status)

    def all_motors_at_initial(self):
        return all(self.current_servo_positions[m] == INITIAL_ANGLES[m] for m in range(1, 5))

    def ir_detection_loop(self):
        while self.running:
            # Check if bin is full
            if self.main_app and "bin_full" in self.main_app.sent_alerts:
                self.ir_status_label.config(text="IR Status: Bin full, detection paused")
                time.sleep(1)  # Pause to reduce CPU usage
                continue  # Skip the rest of the loop

            # Normal IR detection logic (only runs if bin isn't full)
            if self.all_motors_at_initial() and self.object_detected == 0:
                self.ir_status_label.config(text="IR Status: Waiting for object")
                if GPIO.input(IR_PIN) == GPIO.LOW:
                    self.object_detected = 1
                    self.ir_status_label.config(text="IR Status: Object detected")
                    time.sleep(1.5)
                    self.capture_and_detect()
            time.sleep(0.2)  # Regular delay between checks

    def control_led_and_servo(self, object_type):
        self.last_detected_object = object_type
        if object_type:
            self.led_control_callback("servo")
            self.window.after(0, lambda: self.control_leds(object_type))
            object_map = {
                'plastic': 1,
                'metal': 2,
                'paper': 3,
                'glass': 4
            }
            if object_type.lower() in object_map:
                motor_num = object_map[object_type.lower()]
                servo_funcs = {
                    1: self.open_servo_1,
                    2: self.open_servo_2,
                    3: self.open_servo_3,
                    4: self.open_servo_4
                }
                servo_funcs[motor_num]()
                self.led_status_label.config(text=f"LED Status: {object_type} LED On")
        else:
            self.led_status_label.config(text="LED Status: All Off")

    def control_leds(self, object_type):
        if hasattr(self.window, 'master') and hasattr(self.window.master, 'control_leds'):
            self.window.master.control_leds(object_type)

    def capture_and_detect(self):
        # Start buzzer as soon as we capture the image
        self.start_buzzer()
        
        frame = self.camera.capture_array()  # This is in RGB format from Picamera2
        if frame is None:
            self.result_label_yolo.config(text="Error: Failed to capture frame")
            self.result_label_api.config(text="Error: Failed to capture frame")
            self.stop_buzzer()
            return

        # Process in RGB for YOLO
        yolo_results = self.model(frame)  # Pass RGB directly to YOLO
        annotated_frame = frame.copy()  # Work in RGB

        detections = []

        if yolo_results and len(yolo_results) > 0:
            result = yolo_results[0]
            if result.boxes:
                for box in result.boxes:
                    object_name = result.names[int(box.cls)]
                    confidence = float(box.conf)
                    # Map "cardboard" to "paper"
                    if object_name.lower() == "cardboard":
                        object_name = "paper"
                    detections.append((object_name, confidence))
                    xmin, ymin, xmax, ymax = map(int, box.xyxy[0])
                    cv2.rectangle(annotated_frame, (xmin, ymin), (xmax, ymax), (0, 255, 0), 2)  # Green in RGB
                    cv2.putText(annotated_frame, f"YOLO: {object_name} ({confidence:.2f})",
                               (xmin, ymin-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        # Convert to BGR for Roboflow API (matching the working code)
        frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        temp_image_path = "temp_frame.jpg"
        cv2.imwrite(temp_image_path, frame_bgr)

        try:
            api_result = CLIENT.infer(temp_image_path, model_id="my-first-project-wcn11/3")
            if api_result['predictions']:
                for pred in api_result['predictions']:
                    object_name = pred['class']
                    confidence = pred['confidence']
                    # Map "cardboard" to "paper"
                    if object_name.lower() == "cardboard":
                        object_name = "paper"
                    detections.append((object_name, confidence))
                    # Scale coordinates to match frame size
                    frame_height, frame_width = frame.shape[:2]
                    model_input_size = 640  # Assuming model uses 640x640 input
                    scale_x = frame_width / model_input_size
                    scale_y = frame_height / model_input_size
                    x = int((pred['x'] - pred['width'] / 2) * scale_x)
                    y = int((pred['y'] - pred['height'] / 2) * scale_y)
                    w = int(pred['width'] * scale_x)
                    h = int(pred['height'] * scale_y)
                    label = f"API: {object_name} ({confidence:.2f})"
                    cv2.rectangle(annotated_frame, (x, y), (x + w, y + h), (255, 0, 0), 2)  # Red in RGB
                    cv2.putText(annotated_frame, label, (x, y - 25),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
        except Exception as e:
            self.result_label_api.config(text=f"Roboflow API: Error: {e}")
            print(f"Roboflow API error: {e}")

        # Clean up temporary file
        if os.path.exists(temp_image_path):
            os.remove(temp_image_path)

        # Sort detections by confidence (highest first)
        detections.sort(key=lambda x: x[1], reverse=True)

        detected_object = None
        if detections:
            # Take the highest-confidence detection
            detected_object = detections[0][0]
            confidence = detections[0][1]
            self.result_label_yolo.config(text=f"YOLO11: Selected {detected_object} (Confidence: {confidence:.2f})")
            self.result_label_api.config(text=f"Roboflow API: Selected {detected_object} (Confidence: {confidence:.2f})")
        else:
            self.result_label_yolo.config(text="YOLO11: No object detected")
            self.result_label_api.config(text="Roboflow API: No object detected")
            self.stop_buzzer()

        if detected_object:
            self.control_led_and_servo(detected_object)
        else:
            self.control_led_and_servo(None)

        # annotated_frame is in RGB, so no conversion needed for display
        img = Image.fromarray(annotated_frame)
        imgtk = ImageTk.PhotoImage(image=img)
        self.canvas.imgtk = imgtk
        self.canvas.configure(image=imgtk)
        self.window.update()

    def quit(self):
        self.running = False
        for motor, channel in SERVO_CHANNELS.items():
            self.kit.servo[channel].angle = INITIAL_ANGLES[motor]
        self.camera.stop()
        self.stop_buzzer()
        
        # Ensure LED pins are configured as outputs and turn them off
        for pin in LED_PINS.values(): 
            GPIO.output(pin, GPIO.LOW)  # Turn off the LED
        
        self.window.quit()
        self.window.destroy()
