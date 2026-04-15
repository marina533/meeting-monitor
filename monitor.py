"""
monitor.py — Escucha el micrófono durante una reunión y manda alertas por Telegram.
Uso: python monitor.py
Salir: Ctrl+C
"""

import sounddevice as sd
import numpy as np
import requests
import time
import threading
import sys
import signal
from collections import deque

from config import (
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
    SPEECH_THRESHOLD_DB, LOUD_THRESHOLD_DB,
    SPEAKING_RATIO_ALERT, CONTINUOUS_SPEECH_ALERT_SEC,
)

# --- Constantes internas ---
SAMPLE_RATE          = 16000
CHUNK_DURATION       = 0.1        # segundos por chunk de audio
CHUNK_SIZE           = int(SAMPLE_RATE * CHUNK_DURATION)
SPEAKING_WINDOW_SEC  = 120        # ventana para calcular el ratio (2 min)
PAUSE_THRESHOLD_SEC  = 1.5        # silencio > 1.5s = pausa real
RATIO_CHECK_INTERVAL = 15         # chequear ratio cada 15 segundos
MIN_SPEECH_CHUNKS    = 5          # chunks consecutivos mínimos para contar como "hablando" (= 0.5s)

ALERT_COOLDOWN = {
    "volume":     30,
    "continuous": 60,
    "ratio":      90,
}

# --- Estado global ---
speech_history        = deque(maxlen=int(SPEAKING_WINDOW_SEC / CHUNK_DURATION))
last_alert_times      = {}
speaking_start        = None
silence_chunks        = 0
last_ratio_check      = 0
consecutive_speech    = 0   # chunks seguidos por encima del umbral
speech_confirmed      = False  # True cuando ya superó el mínimo de chunks


def rms_to_db(rms: float) -> float:
    return 20 * np.log10(max(float(rms), 1e-10))


def send_telegram(message: str):
    def _send():
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        try:
            requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=5)
            print(f"📨  {message}")
        except Exception as e:
            print(f"❌  Error Telegram: {e}")
    threading.Thread(target=_send, daemon=True).start()


def can_alert(alert_type: str) -> bool:
    now = time.time()
    if now - last_alert_times.get(alert_type, 0) > ALERT_COOLDOWN[alert_type]:
        last_alert_times[alert_type] = now
        return True
    return False


def process_audio(indata, frames, time_info, status):
    global speaking_start, silence_chunks, last_ratio_check
    global consecutive_speech, speech_confirmed

    rms = np.sqrt(np.mean(indata ** 2))
    db  = rms_to_db(rms)
    now = time.time()

    above_threshold = db > SPEECH_THRESHOLD_DB

    if above_threshold:
        consecutive_speech += 1
        silence_chunks = 0

        # Solo confirmar speech si lleva al menos MIN_SPEECH_CHUNKS seguidos
        if consecutive_speech >= MIN_SPEECH_CHUNKS:
            speech_confirmed = True
            if speaking_start is None:
                speaking_start = now
    else:
        consecutive_speech = 0
        silence_chunks += 1
        if silence_chunks * CHUNK_DURATION > PAUSE_THRESHOLD_SEC:
            speech_confirmed = False
            speaking_start   = None

    # Registrar en historial solo speech confirmado
    speech_history.append(1 if speech_confirmed else 0)

    if speech_confirmed:
        # Alerta: volumen muy alto
        if db > LOUD_THRESHOLD_DB and can_alert("volume"):
            send_telegram("🔊 Bajá un poco la voz")

        # Alerta: frase demasiado larga sin pausa
        if speaking_start:
            continuous = now - speaking_start
            if continuous > CONTINUOUS_SPEECH_ALERT_SEC and can_alert("continuous"):
                send_telegram(f"✂️  Llevás {int(continuous)}s hablando sin parar — acortá la frase")

    # Alerta: ratio de tiempo hablando
    if (now - last_ratio_check > RATIO_CHECK_INTERVAL
            and len(speech_history) == speech_history.maxlen):
        last_ratio_check = now
        ratio = sum(speech_history) / len(speech_history)
        if ratio > SPEAKING_RATIO_ALERT and can_alert("ratio"):
            send_telegram(
                f"⏱️  Hablaste el {int(ratio * 100)}% de los últimos 2 min "
                f"— dejá hablar a los demás"
            )


def shutdown(signum=None, frame=None):
    print("\n⏹️  Monitoreo detenido.")
    send_telegram("⏹️ Reunión finalizada")
    time.sleep(1)
    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    print("🎙️  Monitoreo iniciado. Ctrl+C para parar.\n")
    send_telegram("✅ Reunión iniciada — monitoreo activo")
    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            callback=process_audio,
            blocksize=CHUNK_SIZE,
        ):
            while True:
                time.sleep(0.1)

    except sd.PortAudioError as e:
        print(f"\n❌  Error de micrófono: {e}")
        print("Verificá: Preferencias del Sistema → Privacidad y seguridad → Micrófono → activar Terminal")
        sys.exit(1)
