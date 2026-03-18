import RPi.GPIO as GPIO
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# Define GPIO pins for ultrasonic sensors
TRIG_1, ECHO_1 = 17, 18
TRIG_2, ECHO_2 = 23, 25
TRIG_3, ECHO_3 = 22, 12
TRIG_4, ECHO_4 = 27, 24

# Define GPIO pins for LEDs and buzzer (will be passed from main.py)
LED_PINS = {
    1: 4,    # Red LED
    2: 26,   # Yellow LED
    3: 21,   # Blue LED
    4: 15    # Green LED
}
BUZZER = 14

# Email configuration (REPLACE WITH YOUR OWN CREDENTIALS)
SENDER_EMAIL = "your_sender_email@gmail.com"
SENDER_PASSWORD = "your_app_password"
RECIPIENT_EMAIL = ["recipient1@example.com", "recipient2@example.com"]
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

def setup_GPIO():
    GPIO.setmode(GPIO.BCM)
    for trig, echo in [(TRIG_1, ECHO_1), (TRIG_2, ECHO_2), (TRIG_3, ECHO_3), (TRIG_4, ECHO_4)]:
        GPIO.setup(trig, GPIO.OUT)
        GPIO.setup(echo, GPIO.IN)

def measure_distance(trig, echo):
    GPIO.output(trig, GPIO.LOW)
    time.sleep(0.1)
    GPIO.output(trig, GPIO.HIGH)
    time.sleep(0.00001)
    GPIO.output(trig, GPIO.LOW)
    
    while GPIO.input(echo) == GPIO.LOW:
        pulse_start = time.time()
    while GPIO.input(echo) == GPIO.HIGH:
        pulse_end = time.time()
    
    pulse_duration = pulse_end - pulse_start
    distance = (pulse_duration * 17150) + 4
    return round(distance, 2)

def send_email(subject, body):
    try:
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg["To"] = ", ".join(RECIPIENT_EMAIL)
        for recipient in RECIPIENT_EMAIL:
            server.sendmail(SENDER_EMAIL, recipient, msg.as_string())
        server.quit()
        print(f"Email sent successfully: {body}")
    except Exception as e:
        print(f"Error sending email: {e}")

def run_led_pattern(led_control_callback):
    led_control_callback("ultrasonic")  # Request LED control
    sequence = [1, 2, 3, 4, 4, 3, 2, 1]
    for led in sequence:
        GPIO.output(LED_PINS[led], GPIO.HIGH)
        GPIO.output(BUZZER, GPIO.HIGH)
        time.sleep(0.2)
        GPIO.output(LED_PINS[led], GPIO.LOW)
        GPIO.output(BUZZER, GPIO.LOW)
        time.sleep(0.1)  # Small delay between steps
