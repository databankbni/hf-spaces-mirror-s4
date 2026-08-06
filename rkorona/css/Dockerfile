FROM ollama/ollama:latest

# 设置 Ollama 环境变量
ENV OLLAMA_HOST=0.0.0.0:7860
ENV OLLAMA_ORIGINS=*

# 创建启动脚本
RUN echo '#!/bin/sh\n\
ollama serve & \n\
sleep 5 \n\
ollama run deepseek-r1:8b \n\
wait' > /start.sh

RUN chmod +x /start.sh

# 🔥 核心修复：显式重置 ENTRYPOINT，用 sh 直接执行你的脚本
ENTRYPOINT ["/bin/sh", "/start.sh"]
