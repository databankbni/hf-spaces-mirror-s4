FROM python:3.9

WORKDIR /code

COPY ./requirements.txt /code/requirements.txt

# BURASI DEĞİŞTİ: Zaman aşımını önlemek için hazır derlenmiş (pre-built) CPU sürümünü çekiyoruz
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu

COPY . .

CMD ["uvicorn", "main_api:app", "--host", "0.0.0.0", "--port", "7860"]
