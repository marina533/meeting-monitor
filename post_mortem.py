"""
post_mortem.py — Analiza el transcript de una reunión y genera un post-mortem.
Uso: python post_mortem.py transcript.txt
     python post_mortem.py transcript.txt "Maru Ramirez"   ← si tu nombre en el transcript es diferente
"""

import sys
import anthropic
from pathlib import Path

from config import ANTHROPIC_API_KEY, TU_NOMBRE

PROMPT = """Sos un coach de comunicación especializado en personas neurodivergentes.
Analizá el transcript y generá el post-mortem de {NOMBRE} con EXACTAMENTE este formato:

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 POST-MORTEM — {NOMBRE}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎙️ TU PRESENCIA
• Tiempo hablando: X% (calculalo del transcript)
• Intervención más larga: describe cuál fue y cuánto duró
• Interrupciones detectadas: N veces

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🚦 SEMÁFORO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🟢 LO QUE FUNCIONÓ
• [bullet por cada cosa positiva, con cita del transcript]

🟡 CUIDADO
• [bullet por cada cosa en el límite, con cita del transcript]

🔴 A TRABAJAR
• [bullet por cada cosa que salió mal, con cita del transcript]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
👥 DINÁMICA CON CADA PERSONA
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Por cada persona presente (excepto {NOMBRE}):

[Nombre]:
• Cómo fue la interacción con esta persona específicamente
• Si la cortaste, si la escuchaste, si respondiste a lo que dijo
• Una recomendación concreta de cómo relacionarte mejor con ella la próxima vez

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎯 ACCIONES PARA LA PRÓXIMA
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Incluí entre 1 y 3 acciones según cuánto haya para mejorar.
Si la reunión estuvo bien, con 1 alcanza. Solo agregás más si hay evidencia real que lo justifique.
Cada acción tiene que ser ESPECÍFICA (no "escuchá más", sino "antes de responder, repetí en voz alta lo que dijo la otra persona").

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Reglas:
- Siempre citá el transcript como evidencia, nunca asumas
- Si no hay evidencia de algo, no lo inventes — decí "sin evidencia"
- Sé directo pero sin ser cruel
- Máximo 400 palabras en total
"""


def analizar(archivo: str, nombre: str = TU_NOMBRE):
    path = Path(archivo)
    if not path.exists():
        print(f"❌ Archivo no encontrado: {archivo}")
        sys.exit(1)

    transcript = path.read_text(encoding="utf-8")
    prompt     = PROMPT.replace("{NOMBRE}", nombre)

    print(f"🔍 Analizando {path.name} (puede tardar unos segundos)...")

    client  = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2000,
        messages=[{
            "role": "user",
            "content": f"{prompt}\n\n---TRANSCRIPT---\n{transcript}"
        }],
    )

    resultado = message.content[0].text
    output    = path.with_name(path.stem + "_postmortem.md")
    output.write_text(f"# Post-mortem: {path.name}\n\n{resultado}", encoding="utf-8")

    print(f"\n✅ Guardado en: {output}\n")
    print(resultado)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python post_mortem.py archivo_transcript.txt [NombreEnTranscript]")
        sys.exit(1)

    nombre = sys.argv[2] if len(sys.argv) > 2 else TU_NOMBRE
    analizar(sys.argv[1], nombre)
