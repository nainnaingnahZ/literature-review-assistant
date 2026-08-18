# Literature Review Assistant

文献综述写作助手是一套面向叙述性综述、范围综述和系统性综述的 DeepResearch 应用。系统围绕“可复现检索、透明筛选、证据综合、可核验引用”组织完整工作流。

## 核心能力

- 多库检索：OpenAlex、Crossref，可选 arXiv 与 PubMed。
- 本地 RAG：上传 PDF、Word 等文献，解析、切片并写入 Milvus。
- 综述协议：研究问题、综述类型、年份、语言、数据源、纳入和排除标准。
- 文献治理：DOI/题名去重、撤稿排除、同行评审和开放获取标记。
- 筛选工作台：候选文献、纳入/排除/待定决定及排除理由。
- 证据矩阵：主题、研究方法、样本、发现、局限、原文摘录和页码。
- DeepResearch：规划、检索、分析、写作、审核、补充检索和修订。
- 引用输出：GB/T 7714、APA、IEEE、Vancouver、BibTeX、RIS、CSL-JSON。
- 质量评测：RAG 命中率/MRR、筛选 Precision/Recall/F1、引用支持率和并发压测。

## 技术结构

```text
frontend/                 React 19 + TypeScript + Vite + Ant Design
backend/app/router/       FastAPI API
backend/app/service/      RAG、学术检索、DeepResearch 与引用服务
backend/app/models/       用户、会话、文献库、综述项目、筛选和证据模型
backend/evaluation/       检索、筛选、引用和负载评测
docker/                   PostgreSQL 初始化
docker-compose.yml        PostgreSQL、Redis、Milvus、MinIO、etcd
```

## 启动

1. 复制 `backend/.env.example` 为 `backend/.env`，填写模型与搜索密钥。
2. 启动基础服务：`docker compose up -d`。
3. 后端：在 `backend` 目录安装 `requirements.txt`，运行 `python app/app_main.py`。
4. 前端：在 `frontend` 目录运行 `npm install` 和 `npm run dev`。
5. 打开 `http://localhost:5183/`。

后端默认地址为 `http://localhost:8000`，OpenAPI 文档位于 `/docs`。

## 主要 API

- `/auth`：注册、登录与用户信息
- `/sessions`：写作会话与消息
- `/knowledge-bases`：本地文献库和文档切片
- `/literature/search`：学术文献聚合检索
- `/literature/projects`：综述协议与项目管理
- `/literature/candidates`：文献筛选
- `/literature/projects/{id}/evidence-matrix`：证据矩阵
- `/research/stream`：DeepResearch SSE 流程

生产部署前请更换数据库密码和 `JWT_SECRET_KEY`，并限制 CORS 来源。
