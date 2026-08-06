FROM python:3.10-slim

# Arbeitsverzeichnis festlegen
WORKDIR /app

# Abhängigkeiten kopieren und installieren
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Den restlichen Quellcode kopieren
COPY . .

# Port für Hugging Face Spaces freigeben
EXPOSE 7860

# Anwendung starten (Uvicorn bindet sich an Port 7860)
CMD ["python", "app.py"]