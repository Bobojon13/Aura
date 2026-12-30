"""Explicitly authorized, bounded provider routing."""
import os
import re
from providers import ask as provider_ask, load_env, PROVIDERS

SECRET = re.compile(r"(?i)(?:sk-[a-z0-9_-]{12,}|gh[pousr]_[a-z0-9_]{12,}|(?:api[_ -]?key|password|secret|token)\s*[:=]\s*[^\s,;]{5,}|[a-z0-9._%+\-]+@[a-z0-9.-]+\.[a-z]{2,}|\+\d{9,15})")

def ask(messages):
    load_env()
    if os.getenv("AURA_ALLOW_NETWORK") != "1":
        return None, "Сеть отключена; данные не переданы."
    if SECRET.search(" ".join(str(m.get("content", "")) for m in messages)):
        return None, "Возможный секрет или персональные данные; не отправлено."
    allowed = {p.strip() for p in os.getenv("AURA_ALLOWED_PROVIDERS", "").split(",")}
    candidates = [os.getenv("AURA_PROVIDER", "groq").strip().lower()]
    candidates += os.getenv("AURA_FALLBACK", "").lower().replace(" ", "").split(",")
    candidates = list(dict.fromkeys(p for p in candidates if p in PROVIDERS and p in allowed))[:3]
    if not candidates:
        return None, "Нет явно разрешённого провайдера."
    for provider in candidates:
        answer, error = provider_ask(provider, messages)
        if not error:
            return answer, None
        # Do not route around policy, authorization, or an ambiguous timeout.
        if error not in {"Ошибка API HTTP 429.", "Ошибка API HTTP 503."}:
            return None, error
    return None, "Разрешённые провайдеры достигли лимита или временно недоступны."
