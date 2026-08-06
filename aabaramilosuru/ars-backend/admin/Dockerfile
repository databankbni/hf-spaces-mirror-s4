FROM nginx:alpine

# Copy all admin static files
COPY . /usr/share/nginx/html

# HF Spaces uses port 7860
EXPOSE 7860

# Override nginx to listen on 7860
RUN sed -i 's/listen\s*80;/listen 7860;/' /etc/nginx/conf.d/default.conf
