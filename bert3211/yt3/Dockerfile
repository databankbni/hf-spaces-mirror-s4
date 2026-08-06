FROM python:3.10-slim

WORKDIR /app

# Install git dan dependencies untuk build
RUN apt-get update && \
    apt-get install -y git && \
    rm -rf /var/lib/apt/lists/*

# Copy dan install requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy aplikasi
COPY . .

CMD ["python", "app.py"]