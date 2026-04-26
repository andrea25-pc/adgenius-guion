import os
import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from anthropic import Anthropic

app = FastAPI(title="AdGenius - Agente Guionista")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

CANALES = ["TikTok", "Instagram Reels", "Facebook", "YouTube Shorts"]
FORMATOS = ["escenas", "narracion", "dialogo"]
DURACIONES = [15, 30, 60]

class GuionInput(BaseModel):
    nombre: str
    rubro: str
    producto: str
    publico: str = "público general"
    oferta: str = ""
    canal: str = "TikTok"
    formato: str = "escenas"
    duracion_segundos: int = 15

class Escena(BaseModel):
    numero: int
    descripcion_visual: str
    voz: str
    duracion_segundos: int

class GuionResponse(BaseModel):
    titulo: str
    canal: str
    formato: str
    duracion_total: int
    escenas: List[Escena]
    hashtags: List[str]
    guion_completo: str

def construir_prompt(data: GuionInput) -> str:
    instrucciones_formato = {
        "escenas": f"""Formato ESCENAS. Divide en {data.duracion_segundos // 4} escenas.
Para cada escena usa exactamente este formato:
ESCENA [N] ([duración]s):
VISUAL: [qué se ve en cámara]
VOZ: [texto narrado exacto]""",

        "narracion": f"""Formato NARRACIÓN CONTINUA con tiempos.
Usa: (0-5s) texto... (5-12s) texto... etc.
Total: {data.duracion_segundos} segundos de narración fluida.""",

        "dialogo": f"""Formato DIÁLOGO entre dos personas.
PERSONA A: [línea]
PERSONA B: [respuesta]
Alterna naturalmente. Duración total: {data.duracion_segundos} segundos."""
    }

    return f"""Eres un guionista experto en video marketing para redes sociales, especializado en MYPES peruanas.
Escribes guiones que convierten, son auténticos y suenan naturales en español peruano.

DATOS DEL NEGOCIO:
- Nombre: {data.nombre}
- Rubro: {data.rubro}
- Producto/Servicio: {data.producto}
- Público: {data.publico}
- Oferta especial: {data.oferta if data.oferta else "ninguna"}
- Canal: {data.canal}
- Duración: {data.duracion_segundos} segundos

{instrucciones_formato.get(data.formato, instrucciones_formato["escenas"])}

REGLAS DE ORO:
1. El gancho debe ser en los primeros 3 segundos — o pierdes la atención
2. Habla directo al espectador (usa "tú", "te")
3. Español peruano natural — nada formal, nada robótico
4. Si hay oferta, mencíonala con urgencia ("solo hoy", "aprovecha")
5. Cierra siempre con llamada a la acción clara

Después del guión agrega:
HASHTAGS: #hashtag1 #hashtag2 #hashtag3 #hashtag4 #hashtag5

Responde ÚNICAMENTE con JSON válido sin backticks:
{{
  "titulo": "título del video",
  "escenas": [
    {{
      "numero": 1,
      "descripcion_visual": "qué se ve",
      "voz": "texto narrado",
      "duracion_segundos": 5
    }}
  ],
  "hashtags": ["hashtag1", "hashtag2", "hashtag3", "hashtag4", "hashtag5"],
  "guion_completo": "texto completo del guión listo para leer"
}}"""

@app.get("/")
def health():
    return {"status": "ok", "agente": "adgenius-guion"}

@app.post("/generar", response_model=GuionResponse)
async def generar_guion(data: GuionInput):
    if data.canal not in CANALES:
        raise HTTPException(status_code=400, detail=f"Canal inválido. Usa: {', '.join(CANALES)}")
    if data.formato not in FORMATOS:
        raise HTTPException(status_code=400, detail=f"Formato inválido. Usa: {', '.join(FORMATOS)}")
    if data.duracion_segundos not in DURACIONES:
        raise HTTPException(status_code=400, detail=f"Duración inválida. Usa: {DURACIONES}")

    try:
        respuesta = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1200,
            messages=[{"role": "user", "content": construir_prompt(data)}]
        )

        raw = respuesta.content[0].text.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(raw)

        escenas = [Escena(**e) for e in parsed.get("escenas", [])]

        return GuionResponse(
            titulo=parsed.get("titulo", f"Video {data.nombre}"),
            canal=data.canal,
            formato=data.formato,
            duracion_total=data.duracion_segundos,
            escenas=escenas,
            hashtags=parsed.get("hashtags", []),
            guion_completo=parsed.get("guion_completo", "")
        )

    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Error al parsear respuesta: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error interno: {str(e)}")
