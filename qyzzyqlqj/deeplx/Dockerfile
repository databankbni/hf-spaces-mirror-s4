FROM ubuntu:22.04

RUN apt-get update && apt-get install -y \
    curl \
    gzip \
    netcat-openbsd \
    socat \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user
WORKDIR /app

RUN curl -L "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.27/mihomo-linux-amd64-v1.19.27.gz" \
    | gzip -dc > /app/mihomo-bin \
    && chmod +x /app/mihomo-bin

RUN curl -L -o /app/deeplx "https://github.com/OwO-Network/DeepLX/releases/latest/download/deeplx_linux_amd64" \
    && chmod +x /app/deeplx

COPY config.yaml /app/config.yaml
COPY start.sh /app/start.sh

RUN sed -i 's/\r$//' /app/start.sh \
    && chmod +x /app/start.sh \
    && chown -R user:user /app

USER user
EXPOSE 7860
CMD ["/app/start.sh"]