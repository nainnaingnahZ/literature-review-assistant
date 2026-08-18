# Literature Review Assistant API

后端采用 FastAPI，提供认证、会话、本地文献库、学术检索、文献筛选、证据矩阵、引用导出和 DeepResearch 流式写作接口。

从项目根目录启动 PostgreSQL、Redis 与 Milvus：

```sh
docker compose up -d
```

复制并填写配置：

```sh
cp .env.example .env
pip install -r requirements.txt
python app/app_main.py
```

服务默认监听 `http://localhost:8000`，接口文档为 `http://localhost:8000/docs`。
