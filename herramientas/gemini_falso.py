"""Servidor de prueba que imita el streaming de Gemini (solo para pruebas locales)."""
import asyncio, json
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse
app = FastAPI()
@app.post("/v1beta/models/{modelo}:streamGenerateContent")
async def stream(modelo: str, request: Request):
    cuerpo = await request.json()
    if request.headers.get("x-goog-api-key") != "clave-de-prueba":
        return JSONResponse({"error": {"code": 403}}, status_code=403)
    if modelo == "modelo-inexistente":
        return JSONResponse({"error": {"code": 404}}, status_code=404)
    assert "system_instruction" in cuerpo and "CONTEXTO" in cuerpo["contents"][0]["parts"][0]["text"]
    partes = ["Las fracciones se trabajan ", "desde 5° básico: primero se comprenden las fracciones propias [5°·OA7] ",
              "y luego las impropias y los números mixtos [5°·OA8]. ", "En 6° se amplía a operar con ellas [6°·OA6]."]
    async def gen():
        for p in partes:
            await asyncio.sleep(0.15)
            yield "data: " + json.dumps({"candidates": [{"content": {"parts": [{"text": p}], "role": "model"}}]}) + "\r\n\r\n"
    return StreamingResponse(gen(), media_type="text/event-stream")
