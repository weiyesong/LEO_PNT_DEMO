# leo_pnt_demo 容器化运行

该项目已配置为可以完全在 Docker 容器中开发和运行（Python/Streamlit）。

## 方式一：用 VS Code Dev Containers（推荐）

1. 安装扩展：Dev Containers
2. 在 VS Code 执行：`Dev Containers: Reopen in Container`
3. 打开后，所有终端命令都在容器内执行。

## 方式二：使用 docker compose

### 1) 启动容器并运行 Streamlit

```bash
docker compose up -d --build
```

应用运行在 http://localhost:8501

### 2) 进入容器（可选）

```bash
docker compose exec app bash
```

### 3) 停止容器

```bash
docker compose down
```

## 文件说明

- `Dockerfile`：容器镜像定义
- `docker-compose.yml`：容器编排配置
- `.devcontainer/devcontainer.json`：VS Code 容器开发配置
- `.dockerignore`：构建镜像时忽略的文件
- `requirements.txt`：Python 依赖列表

如果你告诉我项目的技术栈（Python / Node.js / Go / Java 等），我可以继续把运行命令、依赖安装、端口映射和热重载都改成可直接一键启动。
