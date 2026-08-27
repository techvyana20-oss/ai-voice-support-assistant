"""
Web server for the support assistant. Serves the website (static/index.html)
and a /chat API endpoint that the page's JavaScript calls.

Speech recognition and text-to-speech both happen IN THE BROWSER (via the
Web Speech API), not in Python — this is what removes the fixed 5-second
recording window from the desktop version: the browser's mic naturally
keeps listening until you stop talking, then sends the final transcript.

Run with:
    uvicorn server:app --reload
Then open http://localhost:8000 in your browser (Chrome recommended —
best Web Speech API support).
"""
import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from main import generate_response

app = FastAPI()

_HERE = os.path.dirname(os.path.abspath(__file__))
# Works whether index.html sits next to this file (flat folder) or in a
# static/ subfolder (the original app/static layout).
_STATIC_DIR = os.path.join(_HERE, "static") if os.path.isdir(os.path.join(_HERE, "static")) else _HERE
_INDEX_PATH = os.path.join(_STATIC_DIR, "index.html")


class ChatRequest(BaseModel):
    message: str
    prior_turns: int = 0


@app.get("/")
def index():
    return FileResponse(_INDEX_PATH)


@app.post("/chat")
def chat(req: ChatRequest):
    result = generate_response(req.message, prior_turns=req.prior_turns)
    return {"answer": result["answer"], "action": result.get("action")}


if os.path.isdir(_STATIC_DIR) and _STATIC_DIR != _HERE:
    app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")