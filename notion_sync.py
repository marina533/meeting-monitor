"""
notion_sync.py — Busca la última meeting note en Notion, extrae el transcript,
corre el post-mortem y manda un resumen a Telegram.

Uso manual:    python3 notion_sync.py
Con delay:     python3 notion_sync.py --wait   (espera 3 min antes de buscar, para que Notion procese)
"""

import requests
import sys
import time
import argparse
from datetime import datetime, timedelta
from pathlib import Path

import anthropic

from config import (
    NOTION_TOKEN, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
    ANTHROPIC_API_KEY, TU_NOMBRE,
)

# --- Setup ---
NOTION_API      = "https://api.notion.com/v1"
NOTION_HEADERS  = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}
TRANSCRIPTS_DIR = Path(__file__).parent / "transcripts"
TRANSCRIPTS_DIR.mkdir(exist_ok=True)


# ── Helpers ────────────────────────────────────────────────────────────────

def send_telegram(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message,
                                  "parse_mode": "Markdown"}, timeout=5)
    except Exception as e:
        print(f"❌ Telegram error: {e}")


def notion_get(path: str) -> dict:
    r = requests.get(f"{NOTION_API}{path}", headers=NOTION_HEADERS, timeout=10)
    return r.json()


def notion_post(path: str, body: dict) -> dict:
    r = requests.post(f"{NOTION_API}{path}", headers=NOTION_HEADERS,
                      json=body, timeout=10)
    return r.json()


# ── Notion fetching ─────────────────────────────────────────────────────────

def search_latest_meeting_notes(hours: int = 4) -> list:
    """Devuelve páginas editadas en las últimas N horas, ordenadas por recencia."""
    data = notion_post("/search", {
        "filter": {"value": "page", "property": "object"},
        "sort": {"direction": "descending", "timestamp": "last_edited_time"},
        "page_size": 20,
    })
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    results = []
    for page in data.get("results", []):
        edited = datetime.fromisoformat(page["last_edited_time"].replace("Z", ""))
        if edited > cutoff:
            results.append(page)
    return results


def get_page_title(page: dict) -> str:
    props = page.get("properties", {})
    for key in ("title", "Name", "Título"):
        prop = props.get(key, {})
        arr  = prop.get("title", [])
        text = "".join(t.get("plain_text", "") for t in arr)
        if text:
            return text
    return "reunion"


def extract_blocks_text(block_id: str, depth: int = 0) -> list[str]:
    """Extrae todo el texto plano de los bloques de una página recursivamente."""
    if depth > 4:
        return []
    data   = notion_get(f"/blocks/{block_id}/children")
    blocks = data.get("results", [])
    lines  = []
    for block in blocks:
        btype = block.get("type", "")
        bdata = block.get(btype, {})
        # Texto del bloque
        rich  = bdata.get("rich_text", [])
        text  = "".join(rt.get("plain_text", "") for rt in rich).strip()
        if text:
            lines.append(text)
        # Bloques especiales con texto en otra clave (ej: callout, quote)
        for key in ("caption", "text"):
            rich2 = bdata.get(key, [])
            if isinstance(rich2, list):
                text2 = "".join(rt.get("plain_text", "") for rt in rich2).strip()
                if text2 and text2 != text:
                    lines.append(text2)
        # Recursivo
        if block.get("has_children"):
            lines.extend(extract_blocks_text(block["id"], depth + 1))
    return lines


# ── Summaries ───────────────────────────────────────────────────────────────

def generate_telegram_highlights(transcript: str, title: str) -> str:
    """Genera un resumen corto con highlights para Telegram."""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    msg = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=300,
        messages=[{
            "role": "user",
            "content": f"""Del siguiente contenido de reunión, extraé los highlights más importantes.

Formato EXACTO (máximo 5 bullets, mínimo 2):
📋 *{title}*

• highlight 1
• highlight 2
• (solo si hay más para decir)

Una línea por bullet, muy concisos.

Contenido:
{transcript[:3000]}""",
        }],
    )
    return msg.content[0].text


# ── Post-mortem ─────────────────────────────────────────────────────────────

def run_postmortem(transcript_path: Path):
    import subprocess
    script = Path(__file__).parent / "post_mortem.py"
    result = subprocess.run(
        [sys.executable, str(script), str(transcript_path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f"❌ Error en post-mortem:\n{result.stderr}")
    else:
        print(result.stdout)


# ── Main ─────────────────────────────────────────────────────────────────────

def sync(wait: bool = False):
    if wait:
        print("⏳ Esperando 3 minutos para que Notion procese el transcript...")
        send_telegram("⏳ Reunión finalizada. Procesando transcript en 3 minutos...")
        time.sleep(180)

    print("🔍 Buscando meeting notes recientes en Notion...")
    pages = search_latest_meeting_notes(hours=4)

    if not pages:
        msg = "ℹ️ No encontré meeting notes recientes en Notion (últimas 4 horas).\nAsegurate de haber conectado la integration a tu workspace."
        print(msg)
        send_telegram(msg)
        return

    # Tomar la más reciente
    page  = pages[0]
    title = get_page_title(page)
    pid   = page["id"]
    print(f"📄 Encontrada: {title}")

    # Extraer texto
    print("📝 Extrayendo contenido...")
    lines = extract_blocks_text(pid)

    if not lines:
        send_telegram(f"❌ No pude extraer contenido de *{title}*.\n¿Conectaste la integration a esa página?")
        return

    transcript = "\n".join(lines)

    # Guardar como .txt
    safe  = "".join(c for c in title if c.isalnum() or c in " _-")[:50].strip()
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    txt_path = TRANSCRIPTS_DIR / f"{stamp}_{safe}.txt"
    txt_path.write_text(transcript, encoding="utf-8")
    print(f"✅ Transcript guardado: {txt_path}")

    # Highlights a Telegram
    print("📨 Generando highlights...")
    highlights = generate_telegram_highlights(transcript, title)
    send_telegram(highlights)

    # Post-mortem completo
    print("🔍 Corriendo post-mortem...")
    run_postmortem(txt_path)

    pm_path = txt_path.with_name(txt_path.stem + "_postmortem.md")
    send_telegram(f"📎 Post-mortem completo guardado en:\n`{pm_path}`")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wait", action="store_true",
                        help="Esperar 3 min antes de buscar (para que Notion procese)")
    args = parser.parse_args()
    sync(wait=args.wait)
