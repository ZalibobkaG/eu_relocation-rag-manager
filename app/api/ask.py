from fastapi import APIRouter

from app.core.db import SessionDep
from app.schemas.ask import AskRequest, AskResponse
from app.services.assistant import ask

router = APIRouter()


@router.post("/ask")
async def ask_assistant(payload: AskRequest, session: SessionDep) -> AskResponse:
    return await ask(session, payload.question)
