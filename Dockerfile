# 1. 指定基础镜像（相当于选择操作系统版本，这里是精简版的 Linux + Python 3.12）
FROM python:3.12-slim

# 2. 设置容器内的工作目录（相当于在 Linux 里执行 mkdir /app && cd /app）
WORKDIR /app

# 3. 将本地的 requirements.txt 复制到容器的 /app 目录下
COPY requirements.txt .

# 4. 在容器内执行 pip 安装依赖（加上清华源加速下载）
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 5. 将当前目录下的所有代码文件复制到容器的 /app 目录下
COPY . .

# 6. 声明容器运行时监听的端口（告诉 Docker 这个容器内部会占用 8000 端口）
EXPOSE 8000

# 7. 容器启动时的默认执行命令（注意：host 必须是 0.0.0.0，否则宿主机访问不到）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]