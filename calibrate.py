"""
calibrate.py — Mide el ruido ambiente de tu Mac y actualiza config.py con umbrales óptimos.
Uso: python calibrate.py
"""

import sounddevice as sd
import numpy as np
import time
import re
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.py"
SAMPLE_RATE = 16000
CHUNK_SIZE  = int(SAMPLE_RATE * 0.1)


def rms_to_db(rms: float) -> float:
    return 20 * np.log10(max(float(rms), 1e-10))


def measure_db(seconds: int, label: str) -> float:
    print(f"\n⏱️  Midiendo {seconds}s de {label}... ", end="", flush=True)
    samples = []

    def callback(indata, frames, time_info, status):
        rms = np.sqrt(np.mean(indata ** 2))
        samples.append(rms_to_db(rms))

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        callback=callback, blocksize=CHUNK_SIZE):
        time.sleep(seconds)

    avg = np.mean(samples)
    peak = np.max(samples)
    print(f"promedio {avg:.1f} dB | pico {peak:.1f} dB")
    return avg, peak


def update_config(speech_threshold: float, loud_threshold: float):
    text = CONFIG_PATH.read_text(encoding="utf-8")

    text = re.sub(
        r"SPEECH_THRESHOLD_DB\s*=\s*-?\d+(\.\d+)?",
        f"SPEECH_THRESHOLD_DB       = {speech_threshold:.0f}",
        text
    )
    text = re.sub(
        r"LOUD_THRESHOLD_DB\s*=\s*-?\d+(\.\d+)?",
        f"LOUD_THRESHOLD_DB         = {loud_threshold:.0f}",
        text
    )
    CONFIG_PATH.write_text(text, encoding="utf-8")
    print(f"\n✅ config.py actualizado:")
    print(f"   SPEECH_THRESHOLD_DB = {speech_threshold:.0f} dB")
    print(f"   LOUD_THRESHOLD_DB   = {loud_threshold:.0f} dB")


def main():
    print("🎙️  Calibración de umbrales de audio")
    print("=" * 40)

    # Paso 1: medir ruido ambiente
    print("\n📍 PASO 1: Ruido ambiente")
    print("Quedate en silencio, como si estuvieras en una reunión sin hablar.")
    input("   Presioná Enter cuando estés listo...")
    noise_avg, noise_peak = measure_db(5, "silencio")

    # Paso 2: medir tu voz normal
    print("\n📍 PASO 2: Tu voz normal")
    print("Hablá como si estuvieras en una reunión, a volumen normal.")
    input("   Presioná Enter y empezá a hablar...")
    speech_avg, speech_peak = measure_db(5, "tu voz")

    # Paso 3: medir voz fuerte
    print("\n📍 PASO 3: Tu voz fuerte")
    print("Hablá un poco más fuerte de lo normal (el límite que no querés cruzar).")
    input("   Presioná Enter y empezá a hablar...")
    loud_avg, loud_peak = measure_db(5, "voz fuerte")

    # Calcular umbrales
    # Speech threshold: punto medio entre ruido y voz normal, con margen
    speech_threshold = round(noise_peak + (speech_avg - noise_peak) * 0.4)
    # Loud threshold: un poco por debajo del promedio de voz fuerte
    loud_threshold   = round(loud_avg - 3)

    print("\n" + "=" * 40)
    print("📊 Resultados:")
    print(f"   Ruido ambiente:  {noise_avg:.1f} dB (pico {noise_peak:.1f})")
    print(f"   Tu voz normal:   {speech_avg:.1f} dB")
    print(f"   Tu voz fuerte:   {loud_avg:.1f} dB")
    print(f"\n   → Umbral de speech: {speech_threshold} dB")
    print(f"   → Umbral de volumen alto: {loud_threshold} dB")

    confirm = input("\n¿Actualizar config.py con estos valores? (s/n): ").strip().lower()
    if confirm == "s":
        update_config(speech_threshold, loud_threshold)
    else:
        print("Cancelado, config.py sin cambios.")


if __name__ == "__main__":
    main()
