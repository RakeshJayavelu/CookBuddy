# 🍳 Cook Buddy

A hands-free, voice-first AI cooking companion. It feels like having a master chef on a live phone call. Say a dish, and Cook Buddy searches the web for a top recipe, scales it to your servings, and walks you through each step by voice. It runs smart timers and checks on your food when time's up ("Have the onions turned golden brown?").

## Quick start

```bash
docker compose up --build
```

This repo includes a `.env` with demo keys (Tavily + Groq), so the command above works as-is. To use your own keys, edit `.env` (see `.env.example` for all options).

Open **http://localhost:3000** in **Chrome or Edge**, which have the best hands-free voice support.

The app boots and shows its main screen without any keys. AI features show a clear "API key not set" message until you add:

| Variable | Purpose |
|---|---|
| `TAVILY_API_KEY` | Web recipe search (required) |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` / `GROQ_API_KEY` | LLM for recipe formatting and coaching (one is required) |
| `GROQ_API_KEY` or `OPENAI_API_KEY` | Whisper speech-to-text fallback for browsers without Web Speech |

## Demo mode (no API keys)

If `TAVILY_API_KEY` or an LLM key is missing, Cook Buddy switches to **built-in demo mode** automatically. The badge reads "Demo Mode — API keys not set". In demo mode:

- Cook Buddy asks which of its 5 built-in recipes you'd like: **Masala Maggi, Masala Tea, Mac and Cheese, Upma, Chithranna**. You can also tap the quick-pick buttons.
- Ingredients are scaled to your servings, and the timers and quality checks work exactly like live mode.
- Coaching is rule-based. It understands *"yes"*, *"not yet"*, *"add 2 minutes"*, *"how much salt?"*, *"how long?"* and *"what's next?"*

The demo recipes live in `backend/fallback.py`.

## How to use

1. Tap the mic and say *"Hyderabadi Biryani for 4"*. You can also type it in the bottom bar.
2. Check off the scaled ingredients, then say **"Start"**.
3. Cook hands-free. Try these voice commands: **next**, **repeat**, **ingredients**, **pause timer**, **resume**, **skip timer**, **stop**. You can also ask anything mid-cook, like *"How much salt again?"* or *"Can I use ghee instead of oil?"*
4. When a timer ends, Cook Buddy asks a quality-check question. Answer naturally. *"Not yet, still pale"* extends the timer, and *"Yes, golden"* moves to the next step.

**Demo tip:** use **Skip Timer (Demo)** to fast-forward waits.

## Architecture

- **Backend:** FastAPI plus a LangGraph `StateGraph`. The recipe flow is `search_recipe` (Tavily) → `format_recipe` (LLM, scaled JSON). The coaching flow is `cooking_coach` (LLM, returns `advance` / `extend_timer` / `answer`).
- **Voice out:** `edge-tts` (`en-IN-NeerjaNeural`) at `/api/tts`. If that fails, the browser's `speechSynthesis` takes over.
- **Voice in:** the browser's Web Speech API, continuous and paused while Cook Buddy speaks. The fallback is recording and sending to `/api/stt` (Whisper via Groq or OpenAI).
- **Frontend:** vanilla HTML/CSS/JS with a state machine: `DISCOVERY → PREP → ACTIVE_STEP → WAITING_TIMER → QUALITY_CHECK → COMPLETED`.

## API

| Method | Path | Body |
|---|---|---|
| GET | `/api/status` | — |
| POST | `/api/recipe` | `{"query": "...", "servings": 4}` |
| POST | `/api/coach` | `{"recipe": {...}, "current_step": 0, "user_message": "...", "awaiting_quality_check": false}` |
| POST | `/api/tts` | `{"text": "..."}` → `audio/mpeg` |
| POST | `/api/stt` | multipart `file` → `{"text": "..."}` |

## Run without Docker

```bash
pip install -r requirements.txt
uvicorn backend.main:app --port 3000
```
