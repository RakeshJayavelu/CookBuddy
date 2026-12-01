"""LangGraph workflow for Cook Buddy.

One StateGraph with a router at START:
  mode == "recipe": search_recipe -> format_recipe -> END
  mode == "coach":  cooking_coach -> END

API clients are created per request, never at import time, so the app
boots even when no keys are configured.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph


class KeyNotSetError(Exception):
    """Raised when a required API key is missing."""

    def __init__(self, message: str = "API key not set. Add TAVILY_API_KEY and an LLM API key to .env to use this feature."):
        super().__init__(message)
        self.message = message


class UpstreamError(Exception):
    """Raised when an external API call fails or returns unusable output."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class CookingState(TypedDict, total=False):
    mode: Literal["recipe", "coach"]
    # recipe flow
    query: str
    servings: int
    search_results: list[dict[str, Any]]
    recipe: dict[str, Any]
    # coach flow
    current_step: int
    user_message: str
    awaiting_quality_check: bool
    coach_response: dict[str, Any]


# ---------------------------------------------------------------------------
# Key detection
# ---------------------------------------------------------------------------

def _env(name: str) -> str:
    return (os.getenv(name) or "").strip()


def tavily_configured() -> bool:
    return bool(_env("TAVILY_API_KEY"))


def detect_llm_provider() -> Optional[str]:
    """Return the configured LLM provider, honoring an optional LLM_PROVIDER override."""
    forced = _env("LLM_PROVIDER").lower()
    keys = {
        "openai": _env("OPENAI_API_KEY"),
        "gemini": _env("GEMINI_API_KEY"),
        "groq": _env("GROQ_API_KEY"),
    }
    if forced in keys and keys[forced]:
        return forced
    for provider in ("openai", "gemini", "groq"):
        if keys[provider]:
            return provider
    return None


def llm_configured() -> bool:
    return detect_llm_provider() is not None


def _get_llm(json_mode: bool = True):
    provider = detect_llm_provider()
    if provider is None:
        raise KeyNotSetError()
    model_override = _env("LLM_MODEL")

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(
            model=model_override or "gpt-4o-mini",
            api_key=_env("OPENAI_API_KEY"),
            temperature=0.2,
            timeout=60,
        )
        return llm.bind(response_format={"type": "json_object"}) if json_mode else llm

    if provider == "groq":
        from langchain_groq import ChatGroq

        llm = ChatGroq(
            model=model_override or "openai/gpt-oss-120b",
            api_key=_env("GROQ_API_KEY"),
            temperature=0.2,
            timeout=60,
        )
        return llm.bind(response_format={"type": "json_object"}) if json_mode else llm

    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=model_override or "gemini-2.5-flash",
        google_api_key=_env("GEMINI_API_KEY"),
        temperature=0.2,
        timeout=60,
    )


def _require_recipe_keys() -> None:
    if not tavily_configured() or not llm_configured():
        raise KeyNotSetError()


def _require_llm_key() -> None:
    if not llm_configured():
        raise KeyNotSetError()


# ---------------------------------------------------------------------------
# JSON helpers
# ---------------------------------------------------------------------------

def _message_text(message: Any) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(str(part.get("text", "")))
            else:
                parts.append(str(part))
        return "".join(parts)
    return str(content)


def _parse_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise UpstreamError("The AI returned an unreadable response. Please try again.")
        try:
            data = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise UpstreamError("The AI returned an unreadable response. Please try again.") from exc
    if not isinstance(data, dict):
        raise UpstreamError("The AI returned an unexpected response. Please try again.")
    return data


def _to_float(value: Any) -> float:
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def _to_int(value: Any) -> int:
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError):
        return 0


def _normalize_recipe(data: dict[str, Any], servings: int) -> dict[str, Any]:
    ingredients = []
    for item in data.get("ingredients") or []:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        ingredients.append(
            {
                "name": str(item.get("name", "")).strip(),
                "amount": _to_float(item.get("amount")),
                "unit": str(item.get("unit") or "").strip(),
            }
        )

    steps = []
    for index, step in enumerate(data.get("steps") or [], start=1):
        if not isinstance(step, dict) or not str(step.get("instruction", "")).strip():
            continue
        steps.append(
            {
                "step_number": index,
                "instruction": str(step.get("instruction", "")).strip(),
                "duration_seconds": _to_int(step.get("duration_seconds")),
                "quality_check_question": str(step.get("quality_check_question") or "").strip(),
            }
        )

    if not steps:
        raise UpstreamError("Could not build a step-by-step recipe from the search results. Try a different dish name.")

    return {
        "title": str(data.get("title") or "Recipe").strip(),
        "cuisine": str(data.get("cuisine") or "").strip(),
        "servings": _to_int(data.get("servings")) or servings,
        "ingredients": ingredients,
        "steps": steps,
    }


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

async def search_recipe(state: CookingState) -> dict[str, Any]:
    _require_recipe_keys()
    from langchain_tavily import TavilySearch

    query = state.get("query", "").strip()
    servings = state.get("servings", 2)
    tool = TavilySearch(max_results=3, search_depth="basic")
    try:
        raw = await tool.ainvoke(
            {"query": f"best rated authentic {query} recipe with ingredients and step by step instructions for {servings} servings"}
        )
    except Exception as exc:  # network / auth errors from Tavily
        raise UpstreamError(f"Recipe search failed: {exc}") from exc

    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            raw = {"results": [{"title": query, "url": "", "content": raw}]}

    results = []
    for item in (raw or {}).get("results", []) if isinstance(raw, dict) else []:
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": (item.get("content") or "")[:4000],
            }
        )
    if not results:
        raise UpstreamError(f"No recipes found on the web for '{query}'. Try another dish.")
    return {"search_results": results}


RECIPE_SYSTEM_PROMPT = """You are a master chef turning web recipe search results into a precise, voice-friendly cooking plan.

Return ONLY a JSON object with exactly this schema:
{
  "title": "string",
  "cuisine": "string",
  "servings": <int>,
  "ingredients": [{"name": "string", "amount": <number>, "unit": "string"}],
  "steps": [
    {
      "step_number": <int>,
      "instruction": "string",
      "duration_seconds": <int>,
      "quality_check_question": "string"
    }
  ]
}

Rules:
- Scale EVERY ingredient amount to exactly the requested number of servings. Use amount 0 and unit "to taste" for salt/garnish when no amount applies.
- Each step's instruction is spoken aloud by a voice assistant: one or two short, clear sentences, no markdown, no numbering.
- Prefer 5 to 12 steps. Split long passive waits (simmering, resting, marinating, baking, boiling) into their own step.
- duration_seconds is the hands-off waiting time for that step in seconds (e.g. simmer 10 minutes = 600). Use 0 if no wait timer is needed.
- quality_check_question is a short yes/no sensory check asked when the timer ends (e.g. "Have the onions turned golden brown?"). Use "" if none applies.
- Base the recipe on the search results; fill small gaps with standard technique for this dish."""


async def format_recipe(state: CookingState) -> dict[str, Any]:
    _require_llm_key()
    servings = state.get("servings", 2)
    sources = "\n\n".join(
        f"### Source {i}: {r['title']} ({r['url']})\n{r['content']}"
        for i, r in enumerate(state.get("search_results", []), start=1)
    )
    llm = _get_llm(json_mode=True)
    try:
        response = await llm.ainvoke(
            [
                ("system", RECIPE_SYSTEM_PROMPT),
                (
                    "human",
                    f"Dish requested: {state.get('query', '')}\nServings: {servings}\n\nWeb search results:\n{sources}",
                ),
            ]
        )
    except Exception as exc:
        raise UpstreamError(f"The AI model call failed: {exc}") from exc

    recipe = _normalize_recipe(_parse_json(_message_text(response)), servings)
    return {"recipe": recipe}


COACH_SYSTEM_PROMPT = """You are Cook Buddy, a warm, encouraging master chef on a live hands-free phone call with someone cooking in their kitchen.
Your reply is spoken aloud, so keep it to one to three short conversational sentences. No markdown, no lists.

Return ONLY a JSON object, choosing exactly one action:
- {"action": "advance", "reply": "..."} when the cook confirms the food is ready / the step is done, or asks to move on.
- {"action": "extend_timer", "extra_seconds": <int>, "reply": "..."} when the food needs more time (e.g. onions still pale). Pick a sensible extra time in seconds (usually 30 to 300).
- {"action": "answer", "reply": "..."} when the cook asks a question or says something that does not finish the step. Answer using the recipe (quote scaled amounts exactly).

Deciding when to advance (this matters, the cook may be talking to someone else in the kitchen):
- Use "advance" ONLY when the cook clearly says the current step is finished or the food passed the check
  (e.g. "done", "onions are golden now", "added the tomatoes", "yes it's thick").
- If the message is unclear, partial, unrelated to cooking (background chatter, TV, talking to family), or just an
  acknowledgement, do NOT advance: use "answer" with a very short reply, such as asking them to say "next" when ready.
- When awaiting_quality_check is true and the cook says it is not ready yet, use "extend_timer".

When advancing, briefly acknowledge (e.g. "Perfect, that looks great.") - do NOT read out the next step; the app will do that."""


async def cooking_coach(state: CookingState) -> dict[str, Any]:
    _require_llm_key()
    recipe = state.get("recipe") or {}
    steps = recipe.get("steps") or []
    index = state.get("current_step", 0)
    current = steps[index] if 0 <= index < len(steps) else {}
    next_step = steps[index + 1] if 0 <= index + 1 < len(steps) else None

    context = {
        "recipe_title": recipe.get("title"),
        "servings": recipe.get("servings"),
        "ingredients": recipe.get("ingredients"),
        "current_step_number": index + 1,
        "total_steps": len(steps),
        "current_step": current,
        "next_step": next_step,
        "awaiting_quality_check": state.get("awaiting_quality_check", False),
        "quality_check_question": current.get("quality_check_question", ""),
    }

    llm = _get_llm(json_mode=True)
    try:
        response = await llm.ainvoke(
            [
                ("system", COACH_SYSTEM_PROMPT),
                (
                    "human",
                    f"Cooking context:\n{json.dumps(context, ensure_ascii=False)}\n\nThe cook just said: \"{state.get('user_message', '')}\"",
                ),
            ]
        )
    except Exception as exc:
        raise UpstreamError(f"The AI model call failed: {exc}") from exc

    data = _parse_json(_message_text(response))
    action = str(data.get("action", "answer")).lower()
    if action not in {"advance", "extend_timer", "answer"}:
        action = "answer"
    result: dict[str, Any] = {"action": action, "reply": str(data.get("reply") or "").strip()}
    if action == "extend_timer":
        extra = _to_int(data.get("extra_seconds")) or 60
        result["extra_seconds"] = min(extra, 3600)
    if not result["reply"]:
        result["reply"] = {
            "advance": "Great, let's move on.",
            "extend_timer": "Let's give it a little more time.",
            "answer": "Sorry, could you say that again?",
        }[action]
    return {"coach_response": result}


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------

def _route(state: CookingState) -> str:
    return "cooking_coach" if state.get("mode") == "coach" else "search_recipe"


def build_graph():
    graph = StateGraph(CookingState)
    graph.add_node("search_recipe", search_recipe)
    graph.add_node("format_recipe", format_recipe)
    graph.add_node("cooking_coach", cooking_coach)
    graph.add_conditional_edges(START, _route, {"search_recipe": "search_recipe", "cooking_coach": "cooking_coach"})
    graph.add_edge("search_recipe", "format_recipe")
    graph.add_edge("format_recipe", END)
    graph.add_edge("cooking_coach", END)
    return graph.compile()


cooking_graph = build_graph()


async def run_recipe(query: str, servings: int) -> dict[str, Any]:
    _require_recipe_keys()
    final = await cooking_graph.ainvoke({"mode": "recipe", "query": query, "servings": servings})
    return final["recipe"]


async def run_coach(recipe: dict[str, Any], current_step: int, user_message: str, awaiting_quality_check: bool) -> dict[str, Any]:
    _require_llm_key()
    final = await cooking_graph.ainvoke(
        {
            "mode": "coach",
            "recipe": recipe,
            "current_step": current_step,
            "user_message": user_message,
            "awaiting_quality_check": awaiting_quality_check,
        }
    )
    return final["coach_response"]
