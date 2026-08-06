# Menggunakan sistem operasi Linux ringan dengan Python 3.9
FROM python:3.9-slim

# Menyiapkan folder kerja di dalam server
WORKDIR /code

# 1. MENGINSTAL ALAT WAJIB UNTUK DLIB DAN OPENCV
RUN apt-get update && apt-get install -y \
    cmake \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# 2. MANTRA ANTI-OOM (Out Of Memory)
# Membatasi proses kompilasi agar hanya menggunakan 1 core secara berurutan
# Ini mencegah RAM melonjak penuh dan mencegah sistem Crash
ENV CMAKE_BUILD_PARALLEL_LEVEL=1
ENV MAKEFLAGS="-j1"

# 3. Meng-copy daftar belanjaan dan menginstalnya
COPY ./requirements.txt /code/requirements.txt
# (Opsional) Meng-update pip terlebih dahulu agar lebih lancar
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

# 4. Meng-copy pengaturan server (user) bawaan Hugging Face
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

WORKDIR $HOME/app

# 5. Meng-copy semua source code milikmu
COPY --chown=user . $HOME/app

# 6. Menjalankan mesin di Port 7860
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]