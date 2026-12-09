from fastapi import FastAPI

from app.api.ask import router as ask_router
from app.api.health import router as health_router
from app.api.search import router as search_router

app = FastAPI(title="rag-relocation-eu")
app.include_router(health_router)
app.include_router(search_router)
app.include_router(ask_router)
