#!/bin/bash
set -e

echo "=== 1. 正在初始化配置目录 ==="
mkdir -p /app/mihomo
cp /app/config.yaml /app/mihomo/config.yaml

echo "=== 2. 启动后台网络代理 (mihomo) ==="
/app/mihomo-bin -d /app/mihomo > /app/mihomo.log 2>&1 &

echo "=== 3. 等待本地代理端口 (7890) 就绪 ==="
PROXY_READY=0
for i in $(seq 1 60); do
    if nc -z 127.0.0.1 7890; then
        PROXY_READY=1
        break
    fi
    sleep 1
done

if [ $PROXY_READY -ne 1 ]; then
    echo "❌ 错误: mihomo 启动超时。"
    exit 1
fi
echo "[-] mihomo 本地代理已成功启动！"

echo "=== 4. 启动前端翻译服务 (DeepLX) ==="
# 饱和式注入代理，确保它能完美走 7890
export ALL_PROXY=http://127.0.0.1:7890
export HTTP_PROXY=http://127.0.0.1:7890
export HTTPS_PROXY=http://127.0.0.1:7890
export http_proxy=http://127.0.0.1:7890
export https_proxy=http://127.0.0.1:7890
export PROXY="http://127.0.0.1:7890"
export proxy="http://127.0.0.1:7890"
export USE_PROXY="http://127.0.0.1:7890"
export TOKEN=""

# 💡 直接后台启动它，不用管端口环境变量，它会自发前往默认的 1188 端口
/app/deeplx > /app/deeplx.log 2>&1 &

echo "[-] 正在等待 DeepLX 初始化并绑定默认 1188 端口..."
sleep 3

# 💡 验证它自己选的 1188 端口是否成功存活
if ! nc -z 127.0.0.1 1188; then
    echo "❌ 错误: DeepLX 核心未能成功监听 1188 端口。以下是最新日志："
    cat /app/deeplx.log
    exit 1
fi
echo "[-] 成功！检测到 DeepLX 已经在 1188 端口就绪！"

echo "=== 5. 用 socat 强行接管 7860 端口并直通转发至 1188 ==="
HF_PORT=${PORT:-7860}

# 🚀 socat 在 7860 门槛上应付 Hugging Face，拿到流量后无损送进 1188
exec socat TCP-LISTEN:$HF_PORT,fork,reuseaddr TCP:127.0.0.1:1188