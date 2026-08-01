"""
SignSense - Laptop-side AI Script (FULL FEATURED VERSION)
=============================================================
Runs on the laptop and handles the "External AI" side of SignSense.
Talks to Arduino over USB serial.

FEATURES:
  1. FORWARD CHANNEL (gesture -> voice + text):
     Reads accelerometer data from Arduino, classifies the gesture using
     the trained ML model, speaks it out loud, and sends it back to the
     Arduino to show on the LCD + beep the buzzer.

  2. REVERSE CHANNEL (speech -> text):
     Listens to the laptop's microphone (using 'sounddevice', NOT pyaudio
     - avoids the Windows build errors pyaudio causes on newer Python),
     converts speech to text, translates it to English (since the LCD can
     only show Latin characters), and sends it to the Arduino's display.

  3. MULTILINGUAL SUPPORT:
     Tap an RFID card to switch the active language profile. Gesture
     output is then spoken in that language (via Google Text-to-Speech),
     and speech input is recognized in that language too.

INSTALL (run once in your terminal):
    python -m pip install pyserial pyttsx3 SpeechRecognition sounddevice numpy gTTS "playsound==1.2.2" deep-translator

NOTE: No pyaudio or pygame needed anywhere in this script (both cause
build errors on newer Python versions like 3.14). playsound is pure
Python and installs instantly.
"""

import serial
import serial.tools.list_ports
import threading
import time
import pickle
import os
import tempfile

import numpy as np
import pyttsx3
import sounddevice as sd
import speech_recognition as sr
from gtts import gTTS
from playsound import playsound
from deep_translator import GoogleTranslator

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------
BAUD_RATE = 9600
WINDOW_SIZE = 20            # accelerometer samples per gesture window
GESTURE_COOLDOWN = 2.0      # seconds between gesture recognitions
MIC_SAMPLE_RATE = 16000
MIC_RECORD_SECONDS = 4      # length of each listening clip
MOTION_THRESHOLD = 1500     # minimum signal variation to count as "a gesture happened"
                             # (raise this if idle still triggers gestures,
                             #  lower it if real gestures are being missed)

# RFID card UID -> language code. Tap a card to switch languages.
# Add your own card UIDs here after scanning them (shown in the console
# when a card is tapped).
LANGUAGE_MAP = {
    # "a1b2c3d4": "en",   # example: English profile
    # "1a2b3c4d": "ta",   # example: Tamil profile
}
DEFAULT_LANGUAGE = "en"
current_language = DEFAULT_LANGUAGE

# ---------------------------------------------------------------------------
# Serial port auto-detect
# ---------------------------------------------------------------------------
def find_arduino_port():
    ports = serial.tools.list_ports.comports()
    for p in ports:
        if "Arduino" in p.description or "CH340" in p.description or "USB" in p.description:
            return p.device
    return None


# ---------------------------------------------------------------------------
# Text-to-Speech (English = fast offline pyttsx3, other languages = gTTS)
# ---------------------------------------------------------------------------
# Text-to-Speech setup happens fresh inside speak() to avoid a known
# pyttsx3-on-Windows bug where a reused engine freezes after one call.


def speak(text, lang="en"):
    print(f"[TTS] Speaking ({lang}): {text}")

    if lang == "en":
        # Re-init the engine each call - pyttsx3 on Windows often freezes
        # after the first call if the same engine instance is reused.
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 160)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"[ERROR] TTS failed: {e}")
        return

    # Non-English: translate then use Google TTS (needs internet)
    try:
        translated = GoogleTranslator(source="en", target=lang).translate(text)
        print(f"[TTS] Translated to {lang}: {translated}")

        tmp_path = os.path.join(tempfile.gettempdir(), "signsense_tts.mp3")
        gTTS(text=translated, lang=lang).save(tmp_path)
        playsound(tmp_path)
    except Exception as e:
        print(f"[ERROR] Multilingual TTS failed ({e}), falling back to English.")
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 160)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e2:
            print(f"[ERROR] Fallback TTS also failed: {e2}")


# ---------------------------------------------------------------------------
# Gesture classification - uses the model trained by train_model.py
# ---------------------------------------------------------------------------
with open("gesture_model.pkl", "rb") as _f:
    _saved = pickle.load(_f)
    gesture_model = _saved["model"]
    gesture_scaler = _saved["scaler"]  # None if RandomForest was the winner


def extract_features(row):
    """Must match extract_features() in train_model.py exactly."""
    xs = np.array(row[0::3], dtype=float)
    ys = np.array(row[1::3], dtype=float)
    zs = np.array(row[2::3], dtype=float)
    mag = np.sqrt(xs**2 + ys**2 + zs**2)

    features = list(row)
    for axis in [xs, ys, zs, mag]:
        features += [axis.mean(), axis.std(), axis.max() - axis.min()]
    return features


def classify_gesture(window):
    flat_row = []
    for x, y, z in window:
        flat_row += [x, y, z]

    features = extract_features(flat_row)
    features = gesture_scaler.transform([features]) if gesture_scaler is not None else [features]

    return gesture_model.predict(features)[0]


def has_real_motion(window):
    """
    Returns True only if the window shows enough movement to be a real
    gesture, not just the device sitting still. Prevents the classifier
    from firing constantly on idle/noise data.
    """
    xs = np.array([p[0] for p in window], dtype=float)
    ys = np.array([p[1] for p in window], dtype=float)
    zs = np.array([p[2] for p in window], dtype=float)
    total_variation = xs.std() + ys.std() + zs.std()
    return total_variation > MOTION_THRESHOLD


# ---------------------------------------------------------------------------
# Forward channel: read Arduino -> classify gesture -> speak + reply
# ---------------------------------------------------------------------------
def forward_channel(ser):
    global current_language
    buffer = []
    last_gesture_time = 0

    while True:
        try:
            line = ser.readline().decode(errors="ignore").strip()
            if not line:
                continue

            if line.startswith("ACC,"):
                parts = line.split(",")
                x, y, z = int(parts[1]), int(parts[2]), int(parts[3])
                buffer.append((x, y, z))

                if len(buffer) >= WINDOW_SIZE:
                    now = time.time()
                    if now - last_gesture_time > GESTURE_COOLDOWN:
                        if has_real_motion(buffer):
                            gesture = classify_gesture(buffer)
                            if gesture:
                                print(f"[GESTURE] Recognized: {gesture}")
                                speak(gesture, lang=current_language)
                                ser.write(f"GESTURE,{gesture}\n".encode())
                                last_gesture_time = now
                        # else: device is idle, skip silently
                    buffer = []

            elif line.startswith("RFID,"):
                uid = line.split(",")[1].strip().lower()
                print(f"[RFID] Card scanned: {uid}")
                if uid in LANGUAGE_MAP:
                    current_language = LANGUAGE_MAP[uid]
                    print(f"[LANGUAGE] Switched to: {current_language}")
                else:
                    print(f"[RFID] Unknown card. Add '{uid}' to LANGUAGE_MAP to assign a language.")

            elif line.startswith("MODE,"):
                mode = line.split(",")[1]
                print(f"[MODE] Switched to: {mode}")

        except Exception as e:
            print(f"[ERROR] forward_channel: {e}")
            time.sleep(1)


# ---------------------------------------------------------------------------
# Reverse channel: mic (via sounddevice, no pyaudio) -> speech-to-text ->
# translate to English (for the LCD) -> send to Arduino
# ---------------------------------------------------------------------------
def record_audio_clip(duration=MIC_RECORD_SECONDS, fs=MIC_SAMPLE_RATE):
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='int16')
    sd.wait()
    return recording.tobytes(), fs


def reverse_channel(ser):
    recognizer = sr.Recognizer()

    print("[STT] Reverse channel ready (speak toward the laptop mic).")
    while True:
        try:
            print("[STT] Listening...")
            raw_audio, fs = record_audio_clip()
            audio_data = sr.AudioData(raw_audio, fs, 2)  # 2 bytes = 16-bit samples

            lang_code = {"en": "en-US", "ta": "ta-IN", "hi": "hi-IN"}.get(current_language, "en-US")
            text = recognizer.recognize_google(audio_data, language=lang_code)
            print(f"[STT] Heard ({lang_code}): {text}")

            # Translate to English before sending to the LCD (Latin-script only)
            if current_language != "en":
                text = GoogleTranslator(source="auto", target="en").translate(text)
                print(f"[STT] Translated to English for LCD: {text}")

            ser.write(f"STT,{text}\n".encode())

        except sr.UnknownValueError:
            pass  # nothing understandable was said, just keep listening
        except sr.RequestError as e:
            print(f"[ERROR] Speech API unavailable: {e}")
            time.sleep(2)
        except Exception as e:
            print(f"[ERROR] reverse_channel: {e}")
            time.sleep(1)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    port = find_arduino_port()
    if not port:
        port = input("Arduino not auto-detected. Enter port manually (e.g. COM3): ").strip()

    print(f"Connecting to Arduino on {port} ...")
    ser = serial.Serial(port, BAUD_RATE, timeout=1)
    time.sleep(2)  # wait for Arduino to reset after serial connection opens
    print("Connected! Starting SignSense AI...\n")

    t1 = threading.Thread(target=forward_channel, args=(ser,), daemon=True)
    t2 = threading.Thread(target=reverse_channel, args=(ser,), daemon=True)
    t1.start()
    t2.start()

    print("SignSense is running (gesture-to-voice AND speech-to-text both active).")
    print("Press Ctrl+C to stop.\n")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping SignSense...")
        ser.close()


if __name__ == "__main__":
    main()
