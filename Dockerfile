FROM python:3.9-slim

# 1. 更换为 USTC 镜像源
RUN sed -i 's/deb.debian.org/mirrors.ustc.edu.cn/g' /etc/apt/sources.list.d/debian.sources && \
    sed -i 's/security.debian.org/mirrors.ustc.edu.cn/g' /etc/apt/sources.list.d/debian.sources

# 2. 安装系统级依赖 (FFmpeg)
# 这一步是必须的，且在 slim 镜像中需要先 update
RUN apt-get update && \
    apt-get install -y ffmpeg && \
    rm -rf /var/lib/apt/lists/*

# 3. 设置工作目录
WORKDIR /app

# 4. 复制依赖文件并安装（使用 USTC pip 镜像源）
COPY requirements.txt .
RUN pip install --no-cache-dir -i https://mirrors.ustc.edu.cn/pypi/web/simple -r requirements.txt

# 4. 复制应用代码
COPY app.py .

# 5. 暴露 Streamlit 默认端口
EXPOSE 8501

# 6. 启动命令
# address=0.0.0.0 允许外部（宿主机）访问容器
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]