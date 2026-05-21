import os
import base64
import requests
from dotenv import load_dotenv

from fastapi import FastAPI, Request, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates


load_dotenv()
API_KEY = os.getenv("PLANT_ID_API_KEY")

app = FastAPI(title="Detector de Plantas Enfermas")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def mensaje_bonito(nombre_planta: str, estado: str) -> str:
    if estado == "sana":
        return f"🌿 Tu {nombre_planta} se ve saludable. Sigue cuidándola con amor."
    return f"🌱 Tu {nombre_planta} necesita atención, pero puede mejorar con buenos cuidados."


def recomendacion_general(enfermedad: str) -> str:
    enfermedad = enfermedad.lower()

    if "leaf spot" in enfermedad or "spot" in enfermedad:
        return (
            "Retira las hojas muy dañadas, evita mojar las hojas al regar, "
            "mejora la ventilación y aplica un fungicida si las manchas avanzan."
        )

    if "fung" in enfermedad or "mildew" in enfermedad or "mold" in enfermedad:
        return (
            "Puede ser un problema de hongos. Evita exceso de humedad, corta hojas afectadas "
            "y usa un fungicida adecuado para plantas ornamentales."
        )

    if "rust" in enfermedad:
        return (
            "Elimina hojas infectadas, evita humedad excesiva y usa fungicida preventivo."
        )

    if "pest" in enfermedad or "insect" in enfermedad:
        return (
            "Revisa el envés de las hojas. Limpia con jabón potásico o agua jabonosa suave."
        )

    return (
        "Retira hojas dañadas, revisa el riego, mejora la ventilación, evita mojar las hojas "
        "y observa la planta durante los próximos días."
    )
def descripcion_enfermedad(enfermedad: str) -> str:
    enfermedad_lower = enfermedad.lower()

    if "diplocarpon" in enfermedad_lower:
        return (
            "Diplocarpon es un hongo asociado comúnmente con la mancha negra en rosales. "
            "Produce manchas oscuras en las hojas, amarillamiento y caída prematura del follaje."
        )

    if "leaf spot" in enfermedad_lower or "spot" in enfermedad_lower:
        return (
            "La mancha foliar causa lesiones oscuras o marrones en las hojas. "
            "Puede aparecer por exceso de humedad, mala ventilación o presencia de hongos."
        )

    if "rust" in enfermedad_lower:
        return (
            "La roya es una enfermedad fúngica que suele formar manchas anaranjadas, amarillas "
            "o marrones en las hojas."
        )

    if "mildew" in enfermedad_lower:
        return (
            "El mildiu es una enfermedad causada por hongos que aparece con humedad alta "
            "y puede provocar manchas, polvo blanco o debilitamiento de las hojas."
        )

    return (
        "La planta presenta señales de enfermedad o estrés. Puede deberse a hongos, exceso de agua, "
        "mala ventilación, falta de nutrientes o daño ambiental."
    )

def analizar_con_plant_id(imagen_bytes: bytes):
    if not API_KEY:
        return {
            "ok": False,
            "error": "Falta configurar la API key en el archivo .env"
        }

    imagen_base64 = base64.b64encode(imagen_bytes).decode("utf-8")

    headers = {
        "Api-Key": API_KEY,
        "Content-Type": "application/json"
    }

    data = {
        "images": [imagen_base64],
        "similar_images": True
    }

    try:
        # 1. IDENTIFICAR LA PLANTA
        url_identificacion = "https://plant.id/api/v3/identification"

        response_planta = requests.post(
            url_identificacion,
            headers=headers,
            json=data,
            timeout=30
        )

        resultado_planta = response_planta.json()
        print("RESPUESTA PLANTA:", resultado_planta)

        nombre_planta = "Planta no identificada"
        confianza_planta = 0

        if "result" in resultado_planta:
            sugerencias = (
                resultado_planta
                .get("result", {})
                .get("classification", {})
                .get("suggestions", [])
            )

            if sugerencias:
                mejor_planta = sugerencias[0]
                nombre_planta = mejor_planta.get("name", "Planta no identificada")
                confianza_planta = round(mejor_planta.get("probability", 0) * 100, 2)

        # 2. ANALIZAR SALUD / ENFERMEDAD
        url_salud = "https://plant.id/api/v3/health_assessment"

        response_salud = requests.post(
            url_salud,
            headers=headers,
            json=data,
            timeout=30
        )

        resultado_salud_api = response_salud.json()
        print("RESPUESTA SALUD:", resultado_salud_api)

        if "result" not in resultado_salud_api:
            return {
                "ok": False,
                "error": "La API respondió, pero no encontró resultado de salud.",
                "detalle": resultado_salud_api
            }

        result = resultado_salud_api.get("result", {})

        salud = result.get("is_healthy", {})
        planta_sana = salud.get("binary", None)
        confianza_salud = round(salud.get("probability", 0) * 100, 2)

        enfermedades = result.get("disease", {}).get("suggestions", [])

        if enfermedades:
            mejor_enfermedad = enfermedades[0]

            nombre_enfermedad = mejor_enfermedad.get(
                "name",
                "Enfermedad no identificada"
            )

            confianza_enfermedad = round(
                mejor_enfermedad.get("probability", 0) * 100,
                2
            )

            descripcion_api = (
                mejor_enfermedad
                .get("details", {})
                .get("description", "")
            )

            if descripcion_api:
                descripcion = descripcion_api
            else:
                descripcion = descripcion_enfermedad(nombre_enfermedad)

            tratamiento = recomendacion_general(nombre_enfermedad)

            return {
                "ok": True,
                "planta": nombre_planta,
                "confianza_planta": confianza_planta,
                "estado": "enferma" if planta_sana is False else "posiblemente enferma",
                "confianza_salud": confianza_salud,
                "enfermedad": nombre_enfermedad,
                "confianza_enfermedad": confianza_enfermedad,
                "descripcion": descripcion,
                "tratamiento": tratamiento,
                "mensaje": mensaje_bonito(nombre_planta, "enferma")
            }

        if planta_sana is True:
            return {
                "ok": True,
                "planta": nombre_planta,
                "confianza_planta": confianza_planta,
                "estado": "sana",
                "confianza_salud": confianza_salud,
                "enfermedad": "No se detectó enfermedad importante",
                "confianza_enfermedad": 0,
                "descripcion": "La planta parece saludable según la imagen enviada.",
                "tratamiento": "Mantén riego adecuado, buena luz y revisa sus hojas con frecuencia.",
                "mensaje": mensaje_bonito(nombre_planta, "sana")
            }

        return {
            "ok": True,
            "planta": nombre_planta,
            "confianza_planta": confianza_planta,
            "estado": "posiblemente enferma",
            "confianza_salud": confianza_salud,
            "enfermedad": "No se identificó una enfermedad específica",
            "confianza_enfermedad": 0,
            "descripcion": "La imagen muestra daño o estrés, pero la API no identificó una enfermedad exacta.",
            "tratamiento": "Retira hojas dañadas, revisa riego, luz, ventilación y posibles hongos o plagas.",
            "mensaje": mensaje_bonito(nombre_planta, "enferma")
        }

    except Exception as e:
        return {
            "ok": False,
            "error": "Ocurrió un error al analizar la imagen.",
            "detalle": str(e)
        }
@app.get("/", response_class=HTMLResponse)
async def inicio(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


@app.post("/analizar")
async def analizar(file: UploadFile = File(...)):
    if not file.content_type.startswith("image/"):
        return {
            "ok": False,
            "error": "Debes subir una imagen válida: JPG, PNG o WEBP."
        }

    imagen_bytes = await file.read()

    if len(imagen_bytes) > 8 * 1024 * 1024:
        return {
            "ok": False,
            "error": "La imagen es muy pesada. Usa una imagen menor a 8 MB."
        }

    resultado = analizar_con_plant_id(imagen_bytes)

    print("RESULTADO FINAL:", resultado)

    return resultado