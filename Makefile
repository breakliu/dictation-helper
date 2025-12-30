.PHONY: help build run stop

# 默认目标
help:
	@echo "听写助手 - 可用命令："
	@echo ""
	@echo "  make build        - 构建 Docker 镜像"
	@echo "  make run          - 运行 Docker 容器"
	@echo "  make stop         - 停止 Docker 容器"
	@echo ""

# Docker 配置
DOCKER_IMAGE = dictation-helper
DOCKER_TAG = latest
DOCKER_CONTAINER = dictation-helper-app
DOCKER_PORT = 8501
APP_PASSWORD ?= 123456

# 构建 Docker 镜像
build:
	@echo "🔨 构建 Docker 镜像..."
	docker build -t $(DOCKER_IMAGE):$(DOCKER_TAG) .
	@echo "✅ 镜像构建完成: $(DOCKER_IMAGE):$(DOCKER_TAG)"

# 运行 Docker 容器
run:
	@echo "🚀 启动 Docker 容器..."
	@docker ps -a | grep $(DOCKER_CONTAINER) > /dev/null && \
		(echo "⚠️  容器已存在，正在删除旧容器..." && docker rm -f $(DOCKER_CONTAINER)) || true
	docker run -d \
		--name $(DOCKER_CONTAINER) \
		-p $(DOCKER_PORT):8501 \
		-e APP_PASSWORD=$(APP_PASSWORD) \
		--restart unless-stopped \
		$(DOCKER_IMAGE):$(DOCKER_TAG)
	@echo "✅ 容器启动成功！"
	@echo "💡 访问地址: http://localhost:$(DOCKER_PORT)"
	@echo "💡 访问密码: $(APP_PASSWORD)"
	@echo "💡 查看日志: make logs"

# 停止容器
stop:
	@echo "🛑 停止 Docker 容器..."
	@docker stop $(DOCKER_CONTAINER) 2>/dev/null || echo "⚠️  容器未运行"
	@docker rm $(DOCKER_CONTAINER) 2>/dev/null || true
	@echo "✅ 容器已停止并删除"

