"""
watcher.py — Corre en background y arranca/para el monitor automáticamente.
Solo activa el monitor cuando hay una reunión real en curso.

Detecta:
  - Google Meet (Chrome)
  - Zoom
  - Microsoft Teams
  - WhatsApp (llamada activa en Mac)
  - Notion AI Meeting Notes (grabando)

Uso: python3 watcher.py  —o—  monitor auto
"""

import subprocess
import time
import sys
from pathlib import Path

SCRIPT_DIR    = Path(__file__).parent
POLL_INTERVAL = 5  # segundos entre chequeos

monitor_process    = None
meeting_was_active = False


# ── Detectores ──────────────────────────────────────────────────────────────

def is_google_meet_active() -> bool:
    """Tab de Google Meet abierta en Chrome."""
    script = '''
    tell application "System Events"
        if not (exists process "Google Chrome") then return "no"
    end tell
    tell application "Google Chrome"
        repeat with w in windows
            repeat with t in tabs of w
                if URL of t contains "meet.google.com" then return "yes"
            end repeat
        end repeat
    end tell
    return "no"
    '''
    try:
        result = subprocess.run(["osascript", "-e", script],
                                capture_output=True, text=True, timeout=3)
        return "yes" in result.stdout
    except Exception:
        return False


def is_zoom_active() -> bool:
    """Zoom corriendo (proceso zoom.us presente)."""
    try:
        result = subprocess.run(["pgrep", "-x", "zoom.us"],
                                capture_output=True, timeout=3)
        return result.returncode == 0
    except Exception:
        return False


def is_teams_active() -> bool:
    """Microsoft Teams corriendo."""
    try:
        result = subprocess.run(["pgrep", "-f", "Microsoft Teams"],
                                capture_output=True, timeout=3)
        return result.returncode == 0
    except Exception:
        return False


def is_whatsapp_call_active() -> bool:
    """WhatsApp abierto en Mac (no hay forma de saber si hay llamada activa sin accesibilidad,
    pero si el proceso existe y el micro está en uso es señal suficiente)."""
    try:
        result = subprocess.run(["pgrep", "-x", "WhatsApp"],
                                capture_output=True, timeout=3)
        if result.returncode != 0:
            return False
        # Verificar si WhatsApp está usando el micrófono
        mic_result = subprocess.run(
            ["lsof", "-c", "WhatsApp"],
            capture_output=True, text=True, timeout=3
        )
        return "coreaudio" in mic_result.stdout.lower() or len(mic_result.stdout) > 2000
    except Exception:
        return False


def is_notion_recording() -> bool:
    """Notion Helper activo (Notion AI está grabando)."""
    try:
        result = subprocess.run(["pgrep", "-f", "Notion Helper"],
                                capture_output=True, timeout=3)
        return result.returncode == 0
    except Exception:
        return False


def detect_meeting() -> str | None:
    """Devuelve el nombre de la app en reunión, o None si no hay ninguna."""
    if is_google_meet_active():   return "Google Meet"
    if is_zoom_active():          return "Zoom"
    if is_teams_active():         return "Microsoft Teams"
    if is_whatsapp_call_active(): return "WhatsApp"
    if is_notion_recording():     return "Notion AI"
    return None


# ── Control del monitor ──────────────────────────────────────────────────────

def start_monitor(app_name: str):
    global monitor_process
    if monitor_process is None or monitor_process.poll() is not None:
        print(f"🎙️  {app_name} detectado — iniciando monitor...")
        monitor_process = subprocess.Popen(
            [sys.executable, str(SCRIPT_DIR / "monitor.py")],
            cwd=str(SCRIPT_DIR)
        )


def stop_monitor():
    global monitor_process
    if monitor_process and monitor_process.poll() is None:
        print("⏹️  Reunión finalizada — deteniendo monitor...")
        monitor_process.terminate()
        monitor_process = None


# ── Main ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("👀 Watcher activo — esperando reuniones (Ctrl+C para parar)...")
    print("   Detecta: Google Meet · Zoom · Teams · WhatsApp · Notion AI\n")
    try:
        while True:
            app = detect_meeting()
            meeting_active = app is not None

            if meeting_active and not meeting_was_active:
                start_monitor(app)
            elif not meeting_active and meeting_was_active:
                stop_monitor()

            meeting_was_active = meeting_active
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        stop_monitor()
        print("\n👋 Watcher detenido.")
