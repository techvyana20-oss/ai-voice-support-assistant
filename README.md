# Techvyana Voice Support Assistant

A free, local-first AI voice support assistant for phone/IVR-style customer
support. Speak or type a question, get an answer back in text and voice —
backed by a real knowledge base and a real order database, not guesses.

No API keys, no billing, no cloud dependency for the AI itself — everything
runs on your own machine using [Ollama](https://ollama.com).

## Features

- **Voice in, voice out** — ask questions by speaking, hear answers spoken back
- **Knowledge base search** — answers grounded in your FAQ content (TF-IDF
  retrieval today; upgradeable to real semantic embeddings later)
- **Real order lookups** — mentions of an order number (spoken or typed,
  digits or spelled out like "one zero zero one") pull live data from a
  SQLite database: item, price, description, status, delivery date
- **Order cancellation** — "cancel order 1001" actually updates the
  database, respecting business rules (can't cancel an order that's
  already shipped)
- **Human agent escalation** — after the AI has had a chance to help,
  asking for a human agent surfaces a real "Call Support Now" button
- **Two front ends**: a browser-based website (voice via the Web Speech
  API — no fixed recording time, it listens until you stop talking) and a
  desktop console version (mic + speakers)

## Project structure

```
kb_store.py      -- knowledge base search (TF-IDF over data/kb_articles.json)
orders_store.py  -- SQLite order database: lookups, cancellation
main.py          -- core pipeline: order detection -> DB lookup / KB search
                     -> AI-generated answer (via Ollama) for anything else
server.py        -- FastAPI backend for the website
index.html       -- the website itself (call-console styled UI)
voice_main.py    -- desktop voice version (mic + speakers, no browser)
kb_articles.json -- sample FAQ content (replace with your real docs)
requirements.txt -- Python dependencies
```

(Files can sit flat in one folder or in the original `app/`/`data/`
subfolder layout — the code detects either.)

## Setup

```bash
# 1. Install Ollama: https://ollama.com/download
# 2. Pull a free local model (one-time, ~2GB)
ollama pull llama3.2

# 3. Install Python dependencies
pip install -r requirements.txt
```

Ollama runs in the background automatically after install.

## Running it

**Website (recommended)** — voice runs in the browser, no fixed timer:
```bash
python -m uvicorn server:app --reload
```
Open **http://127.0.0.1:8000** in Chrome or Edge, press the receiver, and
speak. You can also type in the box at the bottom.

**Desktop version** — mic + speakers, no browser:
```bash
python voice_main.py
```

**Text only** — quick pipeline check, no voice:
```bash
python main.py
```

## Trying it out

Sample orders are pre-loaded (1001–1004). Try:
- "Where is order 1001?"
- "Cancel order 1003"
- "I forgot my password"
- "Connect me to a human agent" (only offers the call button after at
  least one prior exchange — it won't skip straight to a human on the
  very first thing you say)

## Known limitations (and what's next)

- **Retrieval is keyword-based (TF-IDF)**, not true semantic search —
  works when wording overlaps with the KB article, misses paraphrases.
  Next step: real embeddings + a vector database.
- **No memory across turns** — each message is handled independently, so
  "what's that order?" as a follow-up won't recall an order mentioned
  earlier. Would need session-based conversation memory to fix.
- **No real telephony yet** — the website/desktop versions are stand-ins
  for a real phone line. Connecting a real number (via Twilio) is the
  next major step, and it would also make the human-agent call transfer
  work as an actual phone transfer instead of a browser button.
- **Local model quality** — `llama3.2` is small and free, so answers are
  rougher than a hosted model like Claude would give. Good for
  validating the pipeline without spending money.

## Roadmap

1. ✅ Text pipeline: KB retrieval + AI-generated answers
2. ✅ Voice, desktop and browser-based
3. ✅ Real order database: lookups + cancellation
4. ✅ Human agent escalation with a usage gate
5. ⬜ Connect a real phone number via Twilio
6. ⬜ Full call-logging database (`customers`, `calls`, `call_turns`,
   `tickets`) for history, repeat-caller recognition, and ticket handoff
7. ⬜ Upgrade retrieval to real semantic embeddings
