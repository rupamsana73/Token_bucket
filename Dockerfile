FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY manage.py .
COPY clinic clinic
COPY templates templates
CMD ["sh", "-c", "python manage.py migrate && exec python -m uvicorn clinic.asgi:application --host 0.0.0.0 --port 8000 --ws wsproto"]
