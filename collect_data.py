"""
SignSense - Gesture Data Collector
====================================
Run this while your Arduino (with the FINAL integrated sketch) is connected.
It reads the "ACC,x,y,z" lines streaming from Arduino and saves them into
a labeled CSV file you can use to train the gesture classifier.

INSTALL (once):
    pip install pyserial

HOW TO USE:
    1. Run this script: python collect_data.py
    2. Type the gesture name when asked (e.g. HELLO)
    3. Get ready, then press Enter to start recording
    4. Perform the gesture ONCE, clearly, and pause
    5. It automatically stops after capturing one gesture window
    6. Repeat step 2-5 for the SAME gesture 20-30 times (for good accuracy)
    7. Move on to the next gesture name and repeat

All data is appended to gesture_data.csv - never overwritten, so you can
stop and resume anytime.
"""

import serial
import serial.tools.list_ports
import csv
import os
import time

BAUD_RATE = 9600
WINDOW_SIZE = 20          # accelerometer samples captured per gesture
CSV_FILE = "gesture_data.csv"


def find_arduino_port():
    ports = serial.tools.list_ports.comports()
    for p in ports:
        if "Arduino" in p.description or "CH340" in p.description or "USB" in p.description:
            return p.device
    return None


def ensure_csv_header():
    file_exists = os.path.isfile(CSV_FILE)
    if not file_exists:
        with open(CSV_FILE, "w", newline="") as f:
            writer = csv.writer(f)
            header = ["label"]
            for i in range(WINDOW_SIZE):
                header += [f"x{i}", f"y{i}", f"z{i}"]
            writer.writerow(header)


def record_one_gesture(ser):
    """Reads WINDOW_SIZE accelerometer samples and returns them as a flat list."""
    samples = []
    ser.reset_input_buffer()  # discard old buffered lines

    while len(samples) < WINDOW_SIZE:
        line = ser.readline().decode(errors="ignore").strip()
        if line.startswith("ACC,"):
            parts = line.split(",")
            try:
                x, y, z = int(parts[1]), int(parts[2]), int(parts[3])
                samples.append((x, y, z))
            except (ValueError, IndexError):
                continue

    flat = []
    for x, y, z in samples:
        flat += [x, y, z]
    return flat


def main():
    port = find_arduino_port()
    if not port:
        port = input("Arduino not auto-detected. Enter port manually (e.g. COM3): ").strip()

    print(f"Connecting to Arduino on {port} ...")
    ser = serial.Serial(port, BAUD_RATE, timeout=2)
    time.sleep(2)
    print("Connected!\n")

    ensure_csv_header()

    print("=" * 50)
    print("SignSense Gesture Data Collector")
    print("=" * 50)
    print("Type 'quit' as the gesture name to stop.\n")

    total_saved = 0

    while True:
        label = input("Gesture name (e.g. HELLO, THANKS, HELP, YES, NO): ").strip().upper()
        if label == "QUIT":
            break
        if not label:
            continue

        count_input = input(f"How many samples for '{label}'? (default 20): ").strip()
        count = int(count_input) if count_input.isdigit() else 20

        for i in range(count):
            input(f"  [{label}] Sample {i+1}/{count} - press Enter, then perform the gesture...")
            print("    Recording... perform the gesture now!")
            row = record_one_gesture(ser)

            with open(CSV_FILE, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([label] + row)

            total_saved += 1
            print(f"    Saved. (Total samples so far: {total_saved})\n")

        print(f"Done with '{label}'. Move to the next gesture or type 'quit'.\n")

    print(f"\nAll done! {total_saved} samples saved to {CSV_FILE}")
    ser.close()


if __name__ == "__main__":
    main()
