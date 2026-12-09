from fastapi import APIRouter, Request

from app.schemas.ask import AskRequest, AskResponse
from app.services.assistant import ask

router = APIRouter()


@router.post("/ask")
async def ask_assistant(payload: AskRequest, request: Request) -> AskResponse:
    return await ask(request.app.state.assistant_agent, payload.thread_id, payload.question, payload.telegram_user_id)
