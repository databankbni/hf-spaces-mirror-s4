# API SEGNAGNA pour Hugging Face Spaces (SDK Docker).
# HF Spaces lance le conteneur en tant qu'utilisateur uid 1000 et attend
# l'application sur le port 7860.
#
# Construit une image autonome : code + index embarqués, modèles (e5-base +
# voix MMS) téléchargés au build. La clé Gemini est fournie via un "Secret"
# du Space (variable GEMINI_API_KEY).

FROM python:3.12-slim

# ffmpeg : conversion des audios téléphone (m4a/3gp) en WAV pour la
# transcription Gemini (installé en root, avant le passage en user).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Utilisateur non-root imposé par HF Spaces
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/user/.cache/huggingface \
    SEGNAGNA_DATA_DIR=/home/user/app/data

WORKDIR /home/user/app

# 1. Torch CPU d'abord (évite la version CUDA ~2 Go tirée par défaut)
RUN pip install --no-cache-dir --user torch --index-url https://download.pytorch.org/whl/cpu

# 2. Dépendances API
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# 3. Modèles téléchargés au build, AVANT le code : un changement de code ne
#    re-déclenche pas ces étapes (cache Docker). Poids safetensors uniquement.
RUN python -c "from huggingface_hub import snapshot_download as d; \
d('intfloat/multilingual-e5-base', local_dir='data/models/multilingual-e5-base', \
allow_patterns=['*.json','*.txt','*.model','*.safetensors','1_Pooling/*'])"
RUN python -c "from huggingface_hub import snapshot_download as d; \
[d(f'facebook/mms-tts-{l}', local_dir=f'data/models/mms-tts-{l}', \
allow_patterns=['*.json','*.txt','*.model','*.safetensors','vocab.json']) \
for l in ('ewe','gej','kbp')]"

# 4. Code + index (embarqué, ~41 Mo) — en dernier car change le plus souvent
COPY --chown=user app ./app
COPY --chown=user pipeline ./pipeline
COPY --chown=user data ./data

# 5. Tout est local : pas d'appel réseau Hugging Face au runtime
ENV HF_HUB_OFFLINE=1

EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
