# config.py — Lee las credenciales desde el archivo .env
# Copiá .env.example como .env y completá tus valores

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise ValueError(f"Falta la variable {key} en el archivo .env")
    return val

TELEGRAM_BOT_TOKEN = _require("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID   = _require("TELEGRAM_CHAT_ID")
ANTHROPIC_API_KEY  = _require("ANTHROPIC_API_KEY")
NOTION_TOKEN       = _require("NOTION_TOKEN")

TU_NOMBRE = os.getenv("TU_NOMBRE", "Maru")

# --- Umbrales de audio (ajustables según tu voz) ---
# Tip: corré "monitor calibrate" para que se setee automáticamente según tu ambiente
SPEECH_THRESHOLD_DB       = -22   # por debajo = silencio
LOUD_THRESHOLD_DB         = -10   # por encima = estás muy fuerte
SPEAKING_RATIO_ALERT      = 0.70  # si hablaste >70% de los últimos 2 min → alerta
CONTINUOUS_SPEECH_ALERT_SEC = 45  # segundos hablando sin pausa → alerta
