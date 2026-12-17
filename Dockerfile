# Brújula curricular: servidor liviano en Python para Google Cloud Run
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY buscador.py main.py telegram_bot.py ./
COPY datos ./datos
COPY static ./static
# Cloud Run entrega el puerto en la variable PORT (8080 por defecto)
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'"]
