"""Cook Buddy FastAPI app."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# Load .env for local (non-Docker) runs. Missing file is fine; real env vars win.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.graph import (
    KeyNotSetError,
    UpstreamError,
    llm_configured,
    run_coach,
    run_recipe,
    tavily_configured,
)
from backend import fallback
from backend.voice import router as voice_router
from backend.voice import stt_configured


def demo_mode() -> bool:
    """No full key set (Tavily + an LLM) -> route everything to the built-in fallback."""
    return not (tavily_configured() and llm_configured())

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="Cook Buddy", version="1.0.0")
app.include_router(voice_router)


class RecipeRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=300)
    servings: int = Field(2, ge=1, le=50)


class CoachRequest(BaseModel):
    recipe: dict[str, Any]
    current_step: int = Field(0, ge=0)
    user_message: str = Field(..., min_length=1, max_length=1000)
    awaiting_quality_check: bool = False


@app.exception_handler(KeyNotSetError)
async def key_not_set_handler(_: Request, exc: KeyNotSetError):
    return JSONResponse(status_code=400, content={"error": "key_not_set", "message": exc.message})


@app.exception_handler(UpstreamError)
async def upstream_handler(_: Request, exc: UpstreamError):
    return JSONResponse(status_code=502, content={"error": "upstream_error", "message": exc.message})


@app.exception_handler(fallback.FallbackNoMatch)
async def fallback_no_match_handler(_: Request, exc: fallback.FallbackNoMatch):
    return JSONResponse(
        status_code=404,
        content={"error": "not_in_menu", "message": exc.message, "options": fallback.MENU_TITLES},
    )


@app.get("/api/status")
async def status():
    demo = demo_mode()
    return {
        "mode": "demo_fallback" if demo else "live_ai",
        "tavily_configured": tavily_configured(),
        "llm_configured": llm_configured(),
        "stt_configured": stt_configured(),
        "fallback_recipes": fallback.MENU_TITLES if demo else [],
    }


@app.post("/api/recipe")
async def recipe(req: RecipeRequest):
    if demo_mode():
        return fallback.get_recipe(req.query.strip(), req.servings)
    return await run_recipe(req.query.strip(), req.servings)


@app.post("/api/coach")
async def coach(req: CoachRequest):
    if demo_mode():
        return fallback.coach(req.recipe, req.current_step, req.user_message.strip(), req.awaiting_quality_check)
    return await run_coach(req.recipe, req.current_step, req.user_message.strip(), req.awaiting_quality_check)


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
