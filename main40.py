import tkinter as tk
import threading
import RPi.GPIO as GPIO
import time
from datetime import datetime
from servo40 import ObjectDetectionApp
from us40 import setup_GPIO, measure_distance, send_email, run_led_pattern, TRIG_1, ECHO_1, TRIG_2, ECHO_2, TRIG_3, ECHO_3, TRIG_4, ECHO_4

# Shared LED pins
LED_PINS = {
    1: 4,   # Red LED (Paper)
    2: 26,  # Yellow LED (Metal)
    3: 21,  # Blue LED (Plastic)
    4: 15   # Green LED (Glass)
}
BUZZER = 14

class MainApp:
    def __init__(self):
        # GPIO setup for shared resources
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        for pin in LED_PINS.values():
            GPIO.setup(pin, GPIO.OUT)
            GPIO.output(pin, GPIO.LOW)
        GPIO.setup(BUZZER, GPIO.OUT)
        GPIO.output(BUZZER, GPIO.LOW)

        # Setup ultrasonic GPIO
        setup_GPIO()

        # State variables
        self.running = True
        self.led_control = "servo"  # Default to servo control
        self.sent_alerts = set()
        self.servo_app = None

        # Start ultrasonic monitoring thread
        threading.Thread(target=self.ultrasonic_monitoring_loop, daemon=True).start()

        # Start servo app in main thread (Tkinter requires main thread)
        self.root = tk.Tk()
        self.servo_app = ObjectDetectionApp(self.root, self.set_led_control, self)
        self.root.mainloop()

    def set_led_control(self, requester):
        """Callback to switch LED control between servo and ultrasonic"""
        self.led_control = requester
        print(f"LED control set to: {self.led_control}")
        # Immediately update LED states when control changes
        if requester == "servo" and self.servo_app and self.servo_app.object_detected:
            self.control_leds(self.servo_app.last_detected_object)

    def control_leds(self, object_type=None):
        """Control LEDs based on current led_control state"""
        for pin in LED_PINS.values():
            GPIO.output(pin, GPIO.LOW)

        if self.led_control == "servo" and object_type:
            object_map = {
                'plastic': 3,  # Blue LED
                'metal': 2,    # Yellow LED
                'paper': 1,    # Red LED
                'glass': 4     # Green LED
            }
            if object_type.lower() in object_map:
                GPIO.output(LED_PINS[object_map[object_type.lower()]], GPIO.HIGH)
        # Ultrasonic LED control is handled in run_led_pattern

    def ultrasonic_monitoring_loop(self):
        while self.running:
            distances = {
                1: measure_distance(TRIG_1, ECHO_1),
                2: measure_distance(TRIG_2, ECHO_2),
                3: measure_distance(TRIG_3, ECHO_3),
                4: measure_distance(TRIG_4, ECHO_4)
            }
            closest_distance = min(distances.values())
            print(f"Ultrasonic Distances: {distances}")

            if closest_distance < 20:
                self.set_led_control("ultrasonic")  # Force ultrasonic control when bin full
                run_led_pattern(self.set_led_control)
                if "bin_full" not in self.sent_alerts:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    send_email(f"Bin Full Alert at {timestamp}", "Message: Bin is full")
                    self.sent_alerts.add("bin_full")
            else:
                if "bin_full" in self.sent_alerts:
                    self.sent_alerts.remove("bin_full")
                # Switch back to servo control when bin is not full
                if self.led_control == "ultrasonic":
                    self.set_led_control("servo")

            time.sleep(1)

    def cleanup(self):
        self.running = False
        for pin in LED_PINS.values():
            GPIO.output(pin, GPIO.LOW)
        GPIO.output(BUZZER, GPIO.LOW)  # Ensure buzzer is off
        GPIO.cleanup()
        if self.servo_app:
            self.servo_app.quit()

if __name__ == "__main__":
    try:
        app = MainApp()
    except KeyboardInterrupt:
        app.cleanup()
    except Exception as e:
        print(f"Error: {e}")
        app.cleanup()
