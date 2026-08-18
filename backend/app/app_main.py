from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import logging

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from router import document_router, search_router, chat_router, research_router
from router.auth_router import router as auth_router
from router.literature_router import router as literature_router
from router.session_router import router as session_router
from router.knowledge_router import router as knowledge_router
from router.attachment_router import router as attachment_router
from router.memory_router import router as memory_router
from core.database import engine, Base
from sqlalchemy import text
# 导入所有模型以确保它们被注册
from models import (
    User, ChatSession, ChatMessage, ChatAttachment, LongTermMemory,
    KnowledgeBase, Document, ResearchCheckpoint,
    ReviewProject, ScholarlyWork, ReviewCandidate, EvidenceItem,
)

# 创建所有数据表（如果不存在）
Base.metadata.create_all(bind=engine)

# create_all 不会为已有表补列；以下迁移是幂等的，兼容已部署的知识库。
with engine.begin() as connection:
    for statement in (
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS title TEXT",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS authors JSONB DEFAULT '[]'::jsonb",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS publication_year INTEGER",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS doi VARCHAR(255)",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS venue TEXT",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS language VARCHAR(32)",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS peer_reviewed BOOLEAN",
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS academic_metadata JSONB DEFAULT '{}'::jsonb",
    ):
        connection.execute(text(statement))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    logger.info("应用启动中...")

    yield

    # 关闭时执行
    logger.info("应用关闭中...")


app = FastAPI(
    title="文献综述写作助手 API",
    description="基于本地 RAG、学术文献检索与可核验引用的文献综述系统",
    version="2.0.0",
    lifespan=lifespan
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有源，生产环境中应该设置具体的源
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有方法
    allow_headers=["*"],  # 允许所有头
)

# 注册路由
app.include_router(auth_router)
app.include_router(session_router)
app.include_router(knowledge_router)
app.include_router(attachment_router)
app.include_router(memory_router)
app.include_router(document_router)
app.include_router(search_router)
app.include_router(chat_router)
app.include_router(research_router)
app.include_router(literature_router)

@app.get("/health", tags=["system"])
async def health_check():
    return {
        "status": "success",
        "service": "literature-review-assistant",
        "version": app.version,
    }

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
