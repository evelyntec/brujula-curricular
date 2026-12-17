# 🧭 Brújula curricular · Matemática 5° a 8° básico

Buscador de los **Objetivos de Aprendizaje (OA)** de Matemática de 5° a 8° básico del currículum chileno.
Escribe un tema o una pregunta («regla de tres», «porcentajes en 7°», «¿cómo avanzan las fracciones?») y la Brújula muestra
los objetivos relacionados, sus indicadores de evaluación y la página del programa oficial donde aparecen.

## ✨ Qué hace

- **Búsqueda instantánea** sobre 87 objetivos y 471 indicadores, sin servicios externos (menos de 1 ms por consulta).
- **Entiende el lenguaje de la sala de clases**: «quebrados», «regla de tres», «números negativos», «6to»…
- **Progresión 5° → 8°**: muestra cómo avanza un tema curso por curso.
- **Explicación con IA (opcional)**: Gemini redacta una respuesta breve *solo* con los objetivos encontrados y los cita;
  el texto oficial siempre sale del índice, nunca del modelo.
- **Modo «ver cómo busca»**: muestra los términos interpretados, el puntaje de cada objetivo y los tiempos.
- **Funciona aunque la IA no esté disponible**: sin clave o sin cupo, sigue siendo un buscador completo.
- **Brújula de bolsillo en Telegram**: el mismo buscador como bot, para preguntar desde el celular.

## 🏗️ Arquitectura

```
datos/curriculo.json   ← índice de OA e indicadores (extraído de los programas oficiales)
buscador.py            ← BM25 en Python puro + sinónimos docentes + detección de curso
main.py                ← API (FastAPI): /api/buscar, /api/progresion, /api/explicar (streaming), /api/estado
telegram_bot.py        ← bot de Telegram «Brújula de bolsillo» (webhook en /telegram/webhook)
static/index.html      ← interfaz (HTML, CSS y JavaScript sin dependencias)
herramientas/          ← extraer.py (PDF → índice) y verificar.py (índice vs. PDF)
pruebas/               ← pruebas automáticas (pytest)
```

**Decisión de diseño:** el currículum es pequeño y muy estructurado, así que no necesita base de datos vectorial.
El índice completo vive en memoria; la IA se usa solo para redactar, con un contexto de máximo 6 objetivos.

## ▶️ Ejecutar en local

```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

Abre <http://localhost:8080>. Para activar la explicación con IA, define antes la variable `GEMINI_API_KEY`.

| Variable | Para qué sirve | Valor por defecto |
|---|---|---|
| `GEMINI_API_KEY` | Clave de Gemini (Google AI Studio). Sin ella, la Brújula funciona solo como buscador. | — |
| `GEMINI_MODELOS` | Modelos a probar, en orden. | `gemini-3.1-flash-lite,gemini-3.5-flash,gemini-3.5-flash-lite` |
| `LIMITE_VISITANTE` | Explicaciones por visitante cada 10 minutos. | `6` |
| `LIMITE_MINUTO` / `LIMITE_DIA` | Topes globales, pensados para el nivel gratuito de Gemini. | `4` / `250` |
| `TELEGRAM_TOKEN` | Token del bot (lo entrega @BotFather). Sin él, el bot queda apagado. | — |
| `URL_PUBLICA` | Dirección pública del servicio, para registrar el webhook de Telegram. | la del servicio en Cloud Run |
| `LIMITE_TELEGRAM` | Explicaciones por persona en Telegram cada 10 minutos. | `5` |

## 🤖 Brújula de bolsillo (Telegram)

Al arrancar con `TELEGRAM_TOKEN`, el servidor registra solo su webhook, los comandos (/start, /ayuda, /acerca) y la descripción del bot.
Telegram firma cada aviso con una clave derivada del token, y el servidor rechaza los que no la traen.
El bot responde solo en chats privados, usa los mismos topes de Gemini que la web y no guarda mensajes ni datos de quienes escriben:
el límite por persona se lleva en memoria con un resumen (hash) que cambia en cada reinicio.

## 🧪 Pruebas y verificación

```bash
python -m pytest pruebas                                       # buscador, API y límites
python herramientas/verificar.py <carpeta_pdf> datos/curriculo.json   # cada OA e indicador contra su página del PDF
```

## ☁️ Despliegue

Incluye `Dockerfile` para **Google Cloud Run** (escala a cero; el puerto llega en `PORT`).
Configuración sugerida: 1 instancia como máximo, 0 como mínimo, 512 MiB, facturación por solicitudes.
La clave de Gemini se entrega como variable de entorno o secreto del servicio; nunca va en el repositorio.

## 📚 Fuente y alcance

Los textos provienen de los **Programas de Estudio de Matemática de 5°, 6°, 7° y 8° básico** del Ministerio de Educación de Chile
(Unidad de Currículum y Evaluación), disponibles en [curriculumnacional.cl](https://www.curriculumnacional.cl).
Esta es una herramienta **no oficial**, hecha con fines educativos: ante cualquier diferencia, vale el texto publicado por el Mineduc.

Durante la extracción se detectó y corrigió una errata del programa de 7° básico (pág. 67 del PDF: la tabla rotulada «OA 3»
corresponde al OA 4, porcentaje).

---

**Evelyn Álvarez Vásquez** · Profesora de Educación General Básica, Magíster en Didáctica de la Matemática y estudiante de Técnico en Informática
· [evelyntec.com](https://evelyntec.com)
