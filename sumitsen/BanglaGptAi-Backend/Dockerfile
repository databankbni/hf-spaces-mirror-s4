# পাইথনের অফিশিয়াল লাইটওয়েট ইমেজ ব্যবহার করা হয়েছে
FROM python:3.10-slim

# ডকারের ভেতরে ওয়ার্কিং ডিরেক্টরি তৈরি
WORKDIR /code

# পাইথন ক্যাশ ফাইল তৈরি হওয়া বন্ধ করা
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Hugging Face ক্যাশ ডিরেক্টরি সেট করা যেন মডেল ডাউনলোড হতে পারে
ENV HF_HOME=/tmp/huggingface

# সিস্টেমের কিছু প্রয়োজনীয় প্যাকেজ ইনস্টল করা (মডেল বিল্ডে লাগতে পারে)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /lib/apt/lists/*

# requirements.txt কপি এবং ডিপেন্ডেন্সি ইনস্টল করা
COPY ./requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

# বাকি সব কোড ডকার কন্টেইনারে কপি করা
COPY . .

# Hugging Face স্পেসের পারমিশন ঠিক রাখা
RUN chmod -R 777 /code

# FastAPI অ্যাপটি পোর্ট 7860 তে রান করা (Hugging Face এর জন্য নির্দিষ্ট)
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
