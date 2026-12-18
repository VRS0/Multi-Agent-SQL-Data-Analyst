import hashlib
import json
import time

from groq import Groq, RateLimitError

from config import CACHE_DIR, DEFAULT_MODEL
from diskcache import Cache

try:
    cache = Cache(str(CACHE_DIR))
except ImportError:
    cache = {}

client = None
usage = {"tokens": 0, "calls": 0, "cache_hits": 0}


def llm(messages, model=DEFAULT_MODEL, temperature=0, max_tokens=800):
    """Call Groq chat completions with disk caching & rate limit retries"""
    global client
    key = hashlib.sha256(json.dumps([model, messages, temperature, max_tokens], sort_keys=True).encode()).hexdigest()
    
    if key in cache:
        usage["cache_hits"] += 1
        return cache[key]

    if client is None:
        client = Groq()

    for attempt in range(6):
        try:
            chat = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            if chat.usage:
                usage["tokens"] += chat.usage.total_tokens or 0
            usage["calls"] += 1

            out = chat.choices[0].message.content or ""
            cache[key] = out
            time.sleep(0.3)
            return out
        except RateLimitError:
            time.sleep(min(32, 2 ** (attempt + 1)))

    raise RuntimeError("Exceeded rate limit retries !")