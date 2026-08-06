FROM debian:bookworm-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libgomp1 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY llama-server /app/llama-server
COPY model.gguf /app/model.gguf

RUN chmod +x /app/llama-server

EXPOSE 7860

ENTRYPOINT ["/app/llama-server"]
CMD ["-m", "/app/model.gguf", \
     "--host", "0.0.0.0", \
     "--port", "7860", \
     "-c", "32768", \
     "-t", "4", \
     "-lv", "1"]
