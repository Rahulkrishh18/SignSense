# SignSense — AI-Powered Two-Way Sign Language Communicator

**A wearable device that lets the Deaf/Mute community and hearing people have real, two-way conversations — built entirely from a single Arduino component kit.**

Built for [Hackathon/Event Name] · Team [Your Team Name] · [College Name], [Country]

---

## 🎯 The Problem

Over 70 million people worldwide use sign language as their first language. Most existing assistive devices only translate sign → text — they don't let a hearing person reply back. Communication stays one-directional. Commercial gesture-recognition gloves also cost $50–150, putting them out of reach for many families.

## 💡 Our Solution

**SignSense** is a wrist-worn device paired with a laptop that provides genuine **two-way** communication:

- **Forward channel (Sign → Speech):** An MPU6050 motion sensor captures a hand gesture. A trained machine learning model classifies it, speaks it aloud through the laptop, and shows it on the device's LCD.
- **Reverse channel (Speech → Text):** A hearing person speaks. Speech-to-text converts it instantly to text on the LCD for the user to read.
- **Multilingual support:** RFID card profiles let a user switch languages — gestures are spoken in the selected language, and speech recognition adapts too.

Built entirely from our provided competition kit — no extra hardware purchased. The laptop's own mic and speaker replace what would otherwise be a Wi-Fi module, microphone, and speaker, keeping the cost roughly **90% lower** than commercial gesture gloves.

## 🌍 UN Sustainable Development Goal

**SDG 10 — Reduced Inequalities** (Target 10.2): promoting the social and economic inclusion of persons with disabilities through equal, two-way access to everyday communication.

---

## 🛠️ Tech Stack

**Hardware:** Arduino Uno R3 · MPU6050 (accelerometer + gyroscope) · LCD1602 · RC522 RFID module · Joystick · Active buzzer · Status LED

**Software:** Arduino C/C++ · Python 3 · scikit-learn (gesture classification) · Google Speech-to-Text · pyttsx3 / gTTS (text-to-speech) · pyserial (USB communication)

**Tools:** Wokwi (circuit simulation) · GitHub

---

## 📁 Repository Structure

```
├── hardware/
│   ├── signsense_final.ino    # Arduino sketch (sensors, LCD, RFID, buzzer, LED)
│   └── diagram.json           # Wokwi circuit simulation file
├── software/
│   ├── collect_data.py        # Records labeled gesture samples from the Arduino
│   ├── train_model.py         # Trains and saves the gesture classifier
│   ├── signsense_ai.py        # Main laptop AI script (gesture + voice + speech-to-text)
│   └── requirements.txt       # Python dependencies
└── docs/
    ├── SignSense_Presentation.pptx
    └── video_script.md
```

---

## 🚀 Getting Started

1. **Hardware:** Wire the components per the pin mapping in `signsense_final.ino`, or open `hardware/diagram.json` in [Wokwi](https://wokwi.com) to simulate it first.
2. **Upload:** Flash `signsense_final.ino` to your Arduino Uno via the Arduino IDE.
3. **Install dependencies:**
   ```
   pip install -r software/requirements.txt
   ```
4. **Collect gesture data:** `python software/collect_data.py`
5. **Train the model:** `python software/train_model.py`
6. **Run the full system:** `python software/signsense_ai.py`

---

## 👥 Team

- Shakthi Ramachandran N — Team Lead
- Ragulkrishnan V
- Sathish

---

## 📄 License

This project was built for [Hackathon/Event Name]. Feel free to explore and adapt with credit.
