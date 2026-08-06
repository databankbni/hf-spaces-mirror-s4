FROM alpine:latest

# 1. التبديل للـ root لتثبيت كل البرامج وإعداد النظام دفعة واحدة
USER root

# تحديث وتثبيت الحزم (بايثون، ffmpeg، nginx، dos2unix) كمسؤول
RUN apk update && apk add --no-cache \
    python3 \
    ffmpeg \
    nginx \
    dos2unix

# 2. نسخ ملفات الإعداد والتشغيل
COPY nginx.conf /etc/nginx/nginx.conf
COPY start.sh /start.sh

# معالجة ملف التشغيل وإعطائه صلاحية التنفيذ
RUN dos2unix /start.sh && chmod +x /start.sh

# 3. إنشاء مجلد البث ومنح ملكيته بالكامل للمستخدم 1000 (لكي يكتب فيه FFmpeg وسيرفر بايثون بحرية)
# وأيضاً تعديل مجلدات عمل Nginx لكي لا ينهار عند التشغيل بدون صلاحيات root
RUN mkdir -p /usr/share/nginx/html/hls && \
    chown -R 1000:1000 /usr/share/nginx/html/hls /var/lib/nginx /var/log/nginx

# 4. التبديل النهائي والآمن للمستخدم 1000 قبل الإقلاع (كما تفرضه المنصة)
USER 1000

EXPOSE 7860

CMD ["/start.sh"]