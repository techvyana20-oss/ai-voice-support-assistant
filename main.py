"""
Core pipeline (text-only for now, no voice yet):

  caller question -> retrieve relevant KB articles -> generative AI drafts
  an answer using only that retrieved context (RAG) -> return grounded reply

Voice (Whisper for speech-to-text, a TTS engine for the reply) and the
Twilio phone/IVR connection get layered on top of this once this text
pipeline is answering well.

Uses Ollama (https://ollama.com) for the generative AI step — a free,
local model runner. No API key, no billing, runs entirely on your
machine. Install Ollama, then run `ollama pull llama3.2` once before
using this script. Ollama must be running in the background (it starts
automatically after install).
"""
import re
import requests
from kb_store import search_kb
from orders_store import get_order, cancel_order, init_db

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2"

# The real support line to dial when someone asks for a human agent.
# This stays backend-only — it's returned to the frontend as a separate
# "action" field, never inside the visible answer text, so the number is
# never printed in the chat transcript.
HUMAN_AGENT_NUMBER = "+918828640966"  # <-- replace with your real support number

# Phrases that mean "connect me to a person" — expand this list to match
# how your callers actually ask for this.
HUMAN_AGENT_PHRASES = [
    "human agent", "human", "real person", "actual person", "talk to someone",
    "talk to a person", "speak to someone", "speak to a person", "connect me",
    "transfer me", "customer care", "representative",
]

SYSTEM_PROMPT = """You are a phone support assistant for a business. \
Answer the caller's question using ONLY the context provided below (knowledge \
base articles and/or order details). If the context doesn't contain the answer, \
say you'll connect them to a human agent instead of guessing. Keep answers short \
and conversational, like something you'd actually say out loud on a phone call — \
not a written document."""

# Matches a 4+ digit order ID mentioned anywhere in the caller's text,
# e.g. "where is order 1001" or "track 1001". Adjust this pattern to match
# your real order ID format (e.g. "ORD-1001", a UUID, etc).
ORDER_ID_PATTERN = re.compile(r"\b\d{4,}\b")

# Speech-to-text often spells digits out as words ("one zero zero one"
# instead of "1001"). This maps single-digit number words so we can
# reconstruct the numeric order ID before searching for it.
_DIGIT_WORDS = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3",
    "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
    "nine": "9",
}


def _normalize_spoken_digits(text: str) -> str:
    """Collapses runs of spoken-out digit words into numeric strings, e.g.
    'where is order one zero zero one' -> 'where is order 1001'."""
    tokens = text.lower().split()
    out = []
    i = 0
    while i < len(tokens):
        word = tokens[i].strip(",.?!")
        if word in _DIGIT_WORDS:
            run = []
            while i < len(tokens) and tokens[i].strip(",.?!") in _DIGIT_WORDS:
                run.append(_DIGIT_WORDS[tokens[i].strip(",.?!")])
                i += 1
            out.append("".join(run))
        else:
            out.append(tokens[i])
            i += 1
    return " ".join(out)


def _wants_human_agent(caller_text: str) -> bool:
    text = caller_text.lower()
    return any(phrase in text for phrase in HUMAN_AGENT_PHRASES)


def _wants_to_cancel(caller_text: str) -> bool:
    text = caller_text.lower()
    return "cancel" in text or "cancle" in text  # common speech-to-text misspelling


def _extract_order_context(caller_text: str):
    """Looks for an order ID in the caller's text and, if found, fetches
    that order's real details from the database. Returns (order_dict, message)
    where order_dict is None if no order ID was found or it didn't match."""
    normalized = _normalize_spoken_digits(caller_text)
    match = ORDER_ID_PATTERN.search(normalized) or ORDER_ID_PATTERN.search(caller_text)
    if not match:
        return None, None

    order = get_order(match.group())
    if not order:
        return None, f"I couldn't find any order with the number {match.group()}."

    return order, None


def _format_order_answer(order: dict) -> str:
    """Builds the spoken/text answer directly from real database fields —
    this bypasses the AI model entirely for order facts, so numbers and
    statuses are never at risk of being hallucinated or misremembered."""
    parts = [
        f"Order {order['order_id']} is a {order['item']}",
    ]
    if order["description"]:
        parts.append(f"({order['description']})")
    sentence = " ".join(parts) + "."
    sentence += f" Price: {order['price']}." if order["price"] else ""
    sentence += f" Status: {order['status']}."
    if order["expected_delivery"]:
        sentence += f" Expected delivery: {order['expected_delivery']}."
    return sentence


def generate_response(caller_text: str, top_k: int = 2, prior_turns: int = 0) -> dict:
    # Ensure the orders DB exists (safe to call every time — it's a no-op
    # if the table/data already exist).
    init_db()

    if _wants_human_agent(caller_text):
        if prior_turns < 1:
            # No conversation has happened yet — nudge them to describe
            # the issue first instead of routing straight to a human.
            answer = (
                "I can connect you to a human agent, but let's see if I can "
                "help first — what's going on with your order or account?"
            )
            return {
                "caller_text": caller_text,
                "kb_matches": [],
                "order_context": None,
                "answer": answer,
                "action": None,
            }

        answer = "Sure, connecting you to a human agent now. Please hold."
        return {
            "caller_text": caller_text,
            "kb_matches": [],
            "order_context": None,
            "answer": answer,
            # The frontend uses this to actually dial the number (via a
            # tel: link) — the number itself never appears in "answer",
            # so it's never shown in the visible chat transcript.
            "action": {"type": "call", "number": HUMAN_AGENT_NUMBER},
        }

    order, order_error = _extract_order_context(caller_text)

    if order:
        if _wants_to_cancel(caller_text):
            success, message = cancel_order(order["order_id"])
            return {
                "caller_text": caller_text,
                "kb_matches": [],
                "order_context": message,
                "answer": message,
                "action": None,
            }

        # Order found, no cancel intent — answer directly from the
        # database. No AI call for this part, so the facts (price,
        # status, dates) are guaranteed accurate rather than something a
        # local model might guess at.
        answer = _format_order_answer(order)
        return {
            "caller_text": caller_text,
            "kb_matches": [],
            "order_context": answer,
            "answer": answer,
            "action": None,
        }

    if order_error:
        # Caller mentioned an order number, but it doesn't exist — this one
        # is short and safe enough to answer directly too, no AI needed.
        return {
            "caller_text": caller_text,
            "kb_matches": [],
            "order_context": order_error,
            "answer": order_error + " Could you double check the order number?",
            "action": None,
        }

    # No order mentioned — fall back to normal KB search + AI generation.
    kb_matches = search_kb(caller_text, top_k=top_k)
    context = "\n\n".join(f"- {m['title']}: {m['content']}" for m in kb_matches)

    prompt = (
        f"{SYSTEM_PROMPT}\n\nKnowledge base context:\n{context}\n\n"
        f"Caller asked: {caller_text}\n\nYour reply:"
    )

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=60,
        )
        resp.raise_for_status()
        answer = resp.json()["response"].strip()
    except requests.exceptions.ConnectionError:
        answer = (
            "[Could not reach Ollama at localhost:11434 — is it installed and "
            f"running? Showing retrieved context instead]\n\n{context}"
        )

    return {
        "caller_text": caller_text,
        "kb_matches": kb_matches,
        "order_context": None,
        "answer": answer,
        "action": None,
    }


if __name__ == "__main__":
    test_questions = [
        "I forgot my password, can you help?",
        "Are you open on Sundays?",
        "Can I get a refund for my last order?",
    ]
    for q in test_questions:
        result = generate_response(q)
        print(f"\nCaller: {q}")
        print(f"Assistant: {result['answer']}")