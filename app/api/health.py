from fastapi import APIRouter
from sqlalchemy import text

from app.core.db import SessionDep

router = APIRouter()


@router.get("/health")
async def health(session: SessionDep):
    pgvector_version = await session.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
    return {"status": "ok", "pgvector": pgvector_version}
