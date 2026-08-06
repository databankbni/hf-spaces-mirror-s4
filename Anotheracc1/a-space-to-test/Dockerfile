FROM python:3.10

# Crear un usuario para evitar problemas de permisos
RUN useradd -m -u 1000 user
USER user
ENV PATH="/home/user/.local/bin:${PATH}"

WORKDIR /app

# Copiar e instalar requerimientos
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --upgrade -r requirements.txt

# Copiar el código del bot
COPY --chown=user . .

# Exponer el puerto oficial de Hugging Face Spaces
EXPOSE 7860

CMD ["python", "main.py"]

