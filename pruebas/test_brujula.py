"""Pruebas de la Brújula curricular.  Ejecutar con:  python -m pytest pruebas"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.pop("GEMINI_API_KEY", None)

import pytest
from fastapi.testclient import TestClient

import main
from buscador import Buscador

b = Buscador()
cliente = TestClient(main.app)


def test_indice_completo():
    por_curso = {c: sum(1 for o in b.oas if o["curso"] == c) for c in (5, 6, 7, 8)}
    assert por_curso == {5: 27, 6: 24, 7: 19, 8: 17}
    assert all(o["indicadores"] and o["unidad"] in (1, 2, 3, 4) for o in b.oas)


@pytest.mark.parametrize("consulta, esperado", [
    ("regla de tres", "7-OA08"), ("teorema de Pitágoras", "8-OA12"), ("promedio", "5-OA23"),
    ("porcentajes en séptimo", "7-OA04"), ("área del círculo", "7-OA11"), ("números negativos en 7°", "7-OA01"),
    ("cómo sumar quebrados", "6-OA06"), ("plano cartesiano", "5-OA16"), ("función afín", "8-OA10"),
    ("volumen de cubos", "6-OA19"), ("raíz cuadrada", "8-OA04"), ("diagrama de tallo y hojas", "5-OA27"),
])
def test_primer_resultado(consulta, esperado):
    assert b.buscar(consulta)["resultados"][0]["id"] == esperado


def test_detecta_curso_y_codigo():
    assert b.buscar("fracciones en 6°")["curso"] == 6
    assert b.buscar("fracciones 8vo básico")["curso"] == 8
    assert b.buscar("multiplicar por 5")["curso"] is None
    r = b.buscar("OA 5 de 6° básico")
    assert r["modo"] == "codigo" and [o["id"] for o in r["resultados"]] == ["6-OA05"]


def test_filtros_y_listado():
    r = b.buscar("", curso=8, familia="geometria")
    assert r["modo"] == "listado" and [o["oa"] for o in r["resultados"]] == [11, 12, 13, 14]
    assert b.buscar("")["resultados"] == []
    assert b.buscar("dinosaurios")["resultados"] == []


def test_progresion_recorre_los_cuatro_cursos():
    r = b.progresion("cómo avanzan las fracciones en 7°")
    assert r["tema"] == "fracciones"
    assert all(r["cursos"][c] for c in (5, 6, 7, 8))


def test_api_sin_clave_sigue_buscando():
    assert cliente.get("/api/estado").json()["ia"] is False
    assert cliente.get("/api/buscar", params={"q": "ecuaciones"}).json()["resultados"]
    r = cliente.post("/api/explicar", json={"pregunta": "ecuaciones", "ids": ["6-OA11"]})
    assert r.status_code == 503
    assert cliente.get("/").status_code == 200


def test_explicar_valida_la_entrada(monkeypatch):
    monkeypatch.setattr(main, "CLAVE", "x")
    assert cliente.post("/api/explicar", json={"pregunta": "", "ids": ["6-OA11"]}).status_code == 400
    assert cliente.post("/api/explicar", json={"pregunta": "hola", "ids": ["no-existe"]}).status_code == 400


def test_limite_por_visitante(monkeypatch):
    main.por_ip.clear(); main.globales.clear()
    monkeypatch.setattr(main, "POR_MINUTO", 100)
    for _ in range(main.POR_VISITANTE):
        assert main.revisar_limites("1.2.3.4") is None
    assert "máximo" in main.revisar_limites("1.2.3.4")
    assert main.revisar_limites("5.6.7.8") is None


def test_limite_global_por_minuto(monkeypatch):
    main.por_ip.clear(); main.globales.clear()
    monkeypatch.setattr(main, "POR_MINUTO", 2)
    assert main.revisar_limites("a") is None and main.revisar_limites("b") is None
    assert "a la vez" in main.revisar_limites("c")


def test_ip_real_es_la_ultima_de_x_forwarded_for():
    class Falsa:
        headers = {"x-forwarded-for": "1.2.3.4, 203.0.113.9"}
        client = None
    assert main.ip_de(Falsa()) == "203.0.113.9"


def test_cabeceras_de_seguridad():
    for ruta in ("/", "/api/estado", "/favicon.svg"):
        r = cliente.get(ruta)
        assert r.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    politica = cliente.get("/").headers["content-security-policy"]
    assert "script-src 'sha256-" in politica
    assert "'unsafe-inline'" not in politica.split("script-src")[1].split(";")[0]
