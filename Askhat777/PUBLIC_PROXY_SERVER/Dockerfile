# 1. Базовый образ
FROM python:3.10-slim

# 2. Установка необходимых системных утилит
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 3. Настройка рабочей директории
WORKDIR /app

# 4. Создание пользователя для Hugging Face Spaces
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

# 5. Копируем и устанавливаем зависимости
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --upgrade -r requirements.txt

# 6. Копируем сам код прокси (уже как app.py)
COPY --chown=user app.py .

# 7. Настройка порта
ENV PORT=7860
EXPOSE 7860

# 8. Запуск через uvicorn
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]