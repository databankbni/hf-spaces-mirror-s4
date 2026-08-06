---
title: Hidden Control
emoji: 🖥️
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# Hidden Control

Remote control server deployed on HuggingFace Spaces.

## 功能
- 远程Shell命令执行
- 截屏
- 文件传输
- 远程鼠标/键盘控制
- 屏幕直播(截图轮询)

## 部署
上传 `requirements.txt`, `app.py`, `Dockerfile` 到HF Spaces

## 客户端配置
修改 `client/config.json`:
```json
{
  "server_url": "https://profile114.hf.space"
}
```

## 注意
- HF免费容器重启后数据丢失
- 使用HTTP轮询替代WebSocket
