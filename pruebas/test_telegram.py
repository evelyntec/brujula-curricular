"""Pruebas del bot de Telegram (sin conexión real: Telegram y Gemini se simulan)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.pop("GEMINI_API_KEY", None)

import pytest
from fastapi.testclient import TestClient

import main
import telegram_bot

TOKEN = "123456:token-de-prueba"


@pytest.fixture
def bot(monkeypatch):
    """Activa el bot con un token falso y captura lo que enviaría a Telegram."""
    enviados = []

    class Resp:
        status_code = 200
        headers = {"content-type": "application/json"}

        def json(self):
            return {"ok": True, "result": {}}

    async def post_falso(self, url, json=None, **kw):
        if "api.telegram.org" in url:
            enviados.append((url.rsplit("/", 1)[-1], json))
            return Resp()
        raise AssertionError("conexión inesperada")

    async def gemini_falso(instrucciones, pregunta, contexto, max_tokens=500):
        assert "CONTEXTO" not in pregunta and contexto
        return "La regla de tres se trabaja con la proporcionalidad directa e inversa [7°·OA8]."

    monkeypatch.setattr(telegram_bot, "TOKEN", TOKEN)
    monkeypatch.setattr("httpx.AsyncClient.post", post_falso)
    monkeypatch.setattr(main, "CLAVE", "x")
    nuevo = telegram_bot.crear_router(main.buscador, main.revisar_limites, main.armar_contexto, main.codigo, gemini_falso)
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(nuevo)
    main.por_ip.clear(); main.globales.clear()
    return TestClient(app), enviados


def aviso(texto, update_id, chat_tipo="private", uid=42):
    return {"update_id": update_id,
            "message": {"message_id": 1, "chat": {"id": 99, "type": chat_tipo}, "from": {"id": uid}, "text": texto}}


def cabecera(token=TOKEN):
    return {"X-Telegram-Bot-Api-Secret-Token": telegram_bot.secreto_webhook(token)}


def mensajes(enviados):
    return [d for m, d in enviados if m == "sendMessage"]


def test_rechaza_avisos_sin_la_clave_secreta(bot):
    cliente, enviados = bot
    assert cliente.post("/telegram/webhook", json=aviso("hola", 1)).status_code == 403
    assert cliente.post("/telegram/webhook", json=aviso("hola", 2), headers=cabecera("otro")).status_code == 403
    assert enviados == []


def test_sin_token_el_webhook_no_existe():
    cliente = TestClient(main.app)
    assert cliente.post("/telegram/webhook", json=aviso("hola", 1)).status_code == 404
    assert cliente.get("/api/estado").json()["telegram"] is False


def test_start_muestra_bienvenida_aviso_y_ejemplos(bot):
    cliente, enviados = bot
    assert cliente.post("/telegram/webhook", json=aviso("/start", 10), headers=cabecera()).status_code == 200
    m = mensajes(enviados)[0]
    assert "Brújula de bolsillo" in m["text"] and "no oficial" in m["text"] and "No guardo" in m["text"]
    assert len(m["reply_markup"]["inline_keyboard"]) == 4


def test_pregunta_responde_con_explicacion_y_objetivos(bot):
    cliente, enviados = bot
    cliente.post("/telegram/webhook", json=aviso("regla de tres", 11), headers=cabecera())
    m = mensajes(enviados)[0]
    assert "[7°·OA8]" in m["text"] and "7° básico · OA 8" in m["text"] and "no oficial" in m["text"]
    botones = m["reply_markup"]["inline_keyboard"]
    assert botones[0][0]["callback_data"].startswith("p:") and botones[1][0]["url"].endswith("?q=regla%20de%20tres")
    assert len(m["text"]) < 4096


def test_fuera_de_tema_responde_amable_sin_gastar_ia(bot):
    cliente, enviados = bot
    cliente.post("/telegram/webhook", json=aviso("¿quién ganó el mundial?", 12), headers=cabecera())
    m = mensajes(enviados)[0]
    assert "Solo sé del currículum" in m["text"]
    assert not main.globales  # no se usó cupo de Gemini


def test_no_responde_dos_veces_el_mismo_aviso(bot):
    cliente, enviados = bot
    for _ in range(3):
        cliente.post("/telegram/webhook", json=aviso("hola", 13), headers=cabecera())
    assert len(mensajes(enviados)) == 1


def test_ignora_grupos(bot):
    cliente, enviados = bot
    cliente.post("/telegram/webhook", json=aviso("fracciones", 14, chat_tipo="group"), headers=cabecera())
    assert enviados == []


def test_limite_por_usuario_mantiene_la_busqueda(bot, monkeypatch):
    cliente, enviados = bot
    monkeypatch.setattr(main, "POR_MINUTO", 100)
    for i in range(telegram_bot.POR_USUARIO + 1):
        cliente.post("/telegram/webhook", json=aviso("fracciones", 100 + i), headers=cabecera())
    ultimo = mensajes(enviados)[-1]["text"]
    assert "máximo de explicaciones" in ultimo and "OA" in ultimo
    # otra persona sigue teniendo cupo
    cliente.post("/telegram/webhook", json=aviso("fracciones", 200, uid=7), headers=cabecera())
    assert "máximo" not in mensajes(enviados)[-1]["text"]


def test_boton_de_progresion(bot):
    cliente, enviados = bot
    cb = {"update_id": 300, "callback_query": {"id": "c1", "from": {"id": 42}, "data": "p:fracciones",
                                               "message": {"chat": {"id": 99, "type": "private"}}}}
    cliente.post("/telegram/webhook", json=cb, headers=cabecera())
    assert enviados[0][0] == "answerCallbackQuery"
    texto = mensajes(enviados)[0]["text"]
    assert all(f"{c}° básico" in texto for c in (5, 6, 7, 8))


def test_texto_del_usuario_se_escapa(bot):
    cliente, enviados = bot
    cliente.post("/telegram/webhook", json=aviso("<b>fracciones</b> & porcentajes", 400), headers=cabecera())
    assert "&lt;b&gt;fracciones&lt;/b&gt; &amp;" in mensajes(enviados)[0]["text"]


def test_dato_de_boton_cabe_en_64_bytes():
    assert len(telegram_bot.dato_boton("p:", "ñ" * 100).encode()) <= 64


def test_no_guarda_identificadores_reales(bot):
    cliente, _ = bot
    cliente.post("/telegram/webhook", json=aviso("ecuaciones", 500, uid=987654321), headers=cabecera())
    assert not any("987654321" in k for k in main.por_ip)
