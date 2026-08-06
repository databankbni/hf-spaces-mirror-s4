#!/bin/bash
set -e

echo "==> Démarrage de Voilà sur le port interne 8866..."
voila \
    --no-browser \
    --port=8866 \
    --Voila.ip=127.0.0.1 \
    --VoilaConfiguration.frame_ancestors='*' \
    --VoilaConfiguration.show_tracebacks=True \
    --strip_sources=True \
    notebooks/ &

echo "==> Attente du démarrage de Voilà (10 secondes)..."
sleep 10

echo "==> Démarrage de nginx sur le port 7860..."
nginx -g 'daemon off;'
