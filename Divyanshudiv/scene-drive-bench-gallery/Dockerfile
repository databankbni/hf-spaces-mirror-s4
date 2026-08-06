FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py grid.py grid_edge.py grid_edgecompare.py grid_cookbook.py grid_sdg.py grid_sweep.py ./

# HF Spaces expose the app on port 7860.
ENV PORT=7860
EXPOSE 7860

# A writable cache for huggingface_hub downloads.
ENV HF_HOME=/tmp/hf

CMD ["python", "app.py"]
