FROM alpine:latest
RUN apk add --no-cache ffmpeg nginx python3
RUN mkdir -p /var/www/html /run/nginx
RUN echo 'events {} http { include mime.types; server { listen 7860; location / { root /var/www/html; add_header Access-Control-Allow-Origin *; add_header Cache-Control no-cache; } } }' > /etc/nginx/nginx.conf
RUN echo -e '#!/bin/sh\nnginx\nwhile true; do ffmpeg -re -i "$STREAM_URL" -c:v copy -c:a copy -f hls -hls_time 2 -hls_list_size 3 -hls_flags delete_segments -fflags flush_packets /var/www/html/stream.m3u8; sleep 1; done' > /start.sh
RUN chmod +x /start.sh
EXPOSE 7860
CMD ["/start.sh"]