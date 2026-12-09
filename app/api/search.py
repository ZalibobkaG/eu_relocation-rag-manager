from fastapi import APIRouter

from app.core.db import SessionDep
from app.schemas.search import FoundChunk, SearchRequest
from app.services.knowledge import search

router = APIRouter()


@router.post("/search")
async def search_knowledge(payload: SearchRequest, session: SessionDep) -> list[FoundChunk]:
    return await search(session, payload.question, payload.country)
