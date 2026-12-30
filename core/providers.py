import os
import json
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def load_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return

    for line in env_file.read_text().splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(
            key.strip(),
            value.strip().strip('"').strip("'")
        )

PROVIDERS = {
    "openai": {
        "key": "OPENAI_API_KEY",
        "model": "OPENAI_MODEL",
        "base": "OPENAI_BASE_URL",
        "default_base": "https://api.openai.com/v1",
        "type": "openai"
    },
    "claude": {
        "key": "ANTHROPIC_API_KEY",
        "model": "ANTHROPIC_MODEL",
        "base": "ANTHROPIC_BASE_URL",
        "default_base": "https://api.anthropic.com",
        "type": "anthropic"
    },
    "grok": {
        "key": "XAI_API_KEY",
        "model": "XAI_MODEL",
        "base": "XAI_BASE_URL",
        "default_base": "https://api.x.ai/v1",
        "type": "openai"
    },
    "groq": {
        "key": "GROQ_API_KEY", "model": "GROQ_MODEL",
        "base": "GROQ_BASE_URL", "default_base": "https://api.groq.com/openai/v1",
        "type": "openai"
    },
    "kimi": {
        "key": "KIMI_API_KEY",
        "model": "KIMI_MODEL",
        "base": "KIMI_BASE_URL",
        "default_base": "https://api.moonshot.ai/v1",
        "type": "openai"
    },
    "openrouter": {
        "key": "OPENROUTER_API_KEY",
        "model": "OPENROUTER_MODEL",
        "base": "OPENROUTER_BASE_URL",
        "default_base": "https://openrouter.ai/api/v1",
        "type": "openai"
    }
}

def configured_providers():
    load_env()
    result = []

    for name, cfg in PROVIDERS.items():
        key = os.getenv(cfg["key"], "").strip()
        model = os.getenv(cfg["model"], "").strip()

        result.append({
            "name": name,
            "configured": bool(key and model),
            "model_set": bool(model),
            "key_set": bool(key)
        })

    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def allowed_base(base, trusted):
    try:
        a, b = urlsplit(base), urlsplit(trusted)
        return (a.scheme == "https" and a.hostname == b.hostname
                and a.port in (None,443) and a.username is None and a.password is None
                and a.path.rstrip("/") == b.path.rstrip("/")
                and not a.query and not a.fragment)
    except ValueError:
        return False

def ask(provider, messages):
    load_env()

    if provider not in PROVIDERS:
        return None, "Неизвестный провайдер: " + provider

    cfg = PROVIDERS[provider]
    api_key = os.getenv(cfg["key"], "").strip()
    model = os.getenv(cfg["model"], "").strip()
    base = os.getenv(cfg["base"], cfg["default_base"]).rstrip("/")

    if not api_key:
        return None, f"Не задан API-ключ для {provider}."

    if not model:
        return None, f"Не задана модель для {provider}."

    if os.getenv("AURA_ALLOW_NETWORK") != "1":
        return None, "Сетевые запросы отключены. Требуется явное разрешение."
    if provider not in {p.strip() for p in os.getenv("AURA_ALLOWED_PROVIDERS", "").split(",")}:
        return None, "Провайдер не разрешён."
    if not allowed_base(base, cfg["default_base"]):
        return None, "Непроверенный адрес API."
    if not messages or sum(len(str(m.get("content",""))) for m in messages) > 12000:
        return None, "Слишком большой контекст (максимум 12000 символов)."

    if cfg["type"] == "anthropic":
        return ask_anthropic(base, api_key, model, messages)

    return ask_openai(base, api_key, model, messages)

def ask_openai(base, api_key, model, messages):
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 1024
    }

    request = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key
        },
        method="POST"
    )

    return send_request(request, "openai")

def ask_anthropic(base, api_key, model, messages):
    system_parts = [
        item["content"] for item in messages
        if item.get("role") == "system"
    ]

    conversation = [
        {"role": item["role"], "content": item["content"]}
        for item in messages
        if item.get("role") in ("user", "assistant")
    ]

    payload = {
        "model": model,
        "max_tokens": 1024,
        "messages": conversation
    }

    if system_parts:
        payload["system"] = "\n\n".join(system_parts)

    request = urllib.request.Request(
        base + "/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01"
        },
        method="POST"
    )

    return send_request(request, "anthropic")

def send_request(request, api_type):
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                return None, "Слишком большой ответ."
            result = json.loads(raw.decode("utf-8"))

        if api_type == "anthropic":
            parts = result.get("content", [])
            answer = "\n".join(
                item.get("text", "")
                for item in parts
                if item.get("type") == "text"
            )
        else:
            answer = result["choices"][0]["message"]["content"]

        if isinstance(answer, list):
            answer = "\n".join(
                item.get("text", "")
                for item in answer
                if isinstance(item, dict)
            )

        if not isinstance(answer, str) or not answer.strip():
            return None, "API не вернул текст."

        return answer, None

    except urllib.error.HTTPError as error:
        return None, f"Ошибка API HTTP {error.code}."
    except urllib.error.URLError:
        return None, "Не удалось подключиться к API."
    except TimeoutError:
        return None, "Превышено время ожидания."
    except (KeyError, IndexError, ValueError):
        return None, "API вернул неожиданный ответ."
    except Exception as error:
        return None, f"Ошибка: {type(error).__name__}"
