---
title: VCPro HLS Unified
emoji: 🎬
colorFrom: blue
colorTo: indigo
sdk: gradio
app_file: app.py
python_version: "3.11"
pinned: false
---

# VCPro HLS Unified — HuggingFace Spaces

Versión Gradio de VCPro HLS Unified. Misma lógica que la app de escritorio
(Tkinter): renderizado HLS con ffmpeg (copiar / desde cero / auto con
miniaturas), subida a HuggingFace Buckets, subida opcional a GitHub, descarga
por yt-dlp o BitTorrent (aria2c), y búsqueda TMDb para nombrar series/películas.

## Archivos de este Space
- `app.py` — toda la lógica (backend) + interfaz Gradio.
- `requirements.txt` — dependencias Python (gradio, huggingface_hub, requests, yt-dlp).
- `packages.txt` — dependencias de sistema instaladas vía apt: `ffmpeg`, `aria2`, `git`
  (necesarias para renderizado, descarga BitTorrent y subida a GitHub por lotes).

## Notas importantes
- **Almacenamiento efímero**: el almacenamiento de una Space normalmente se
  reinicia al reconstruirse/reiniciarse. Los archivos temporales se guardan en
  `Videos_Procesados/` junto a `app.py`. Si necesitas persistencia entre
  reinicios, habilita "Persistent storage" en la configuración del Space.
- **Tokens**: el Token HF y el Token GH se piden en la interfaz (campos tipo
  password) y no se guardan en ningún sitio; viajan solo en memoria durante la
  sesión. Para uso privado, considera usar `Secrets` del Space en vez de
  pegarlos cada vez, y adaptar el código para leerlos con `os.environ`.
- **BitTorrent**: gracias a `packages.txt`, `aria2c` se instala automáticamente
  al construir la imagen. Si por alguna razón no está disponible, la app
  intentará descargar un binario estático de aria2 para Linux como respaldo.
- **Carpeta Contenedora**: puedes subir los archivos de una carpeta HLS ya
  renderizada (usa el selector de archivos múltiple) o, si el Space tiene
  almacenamiento persistente, indicar directamente una ruta local existente.
- **Recursos**: el render "desde cero" o "auto" usa libx264 con `preset fast`;
  en hardware compartido (CPU básica) puede ser lento para videos largos —
  considera usar una Space con más CPU o el modo "Copiar" cuando sea posible.

## Ejecutar localmente
```bash
pip install -r requirements.txt
python app.py
```