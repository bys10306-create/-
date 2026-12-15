"""طبقة الذكاء: مزوّد متوافق مع OpenAI (llama.cpp محلي أو خدمة مجانية).

لا يوجد ارتباط بمزوّد واحد: غيّر LLM_BASE_URL / LLM_API_KEY / LLM_MODEL في .env
وسيعمل مع أي خدمة تدعم POST {BASE_URL}/chat/completions (Gemini عبر واجهته
المتوافقة، Groq، OpenRouter، Ollama، llama.cpp...).
"""
import hashlib
import json
import os
import re
import threading
import time

import httpx

from . import config

# عدّاد استهلاك لكل خيط: كل مهمة تجمع استهلاكها ثم تأخذه وتصفّره.
_usage = threading.local()


def _record_usage(data: dict) -> None:
    usage = data.get("usage") if isinstance(data, dict) else None
    if not isinstance(usage, dict):
        return
    entries = getattr(_usage, "entries", None)
    if entries is None:
        entries = []
        _usage.entries = entries
    entries.append({
        "input_tokens": int(usage.get("prompt_tokens") or 0),
        "output_tokens": int(usage.get("completion_tokens") or 0),
    })


def reset_usage() -> None:
    _usage.entries = []


def take_usage() -> dict:
    """Total usage since the last take, with an optional USD cost."""
    entries = getattr(_usage, "entries", [])
    _usage.entries = []
    input_tokens = sum(entry["input_tokens"] for entry in entries)
    output_tokens = sum(entry["output_tokens"] for entry in entries)
    return {
        "calls": len(entries),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(
            input_tokens / 1_000_000 * config.PRICE_INPUT_PER_M
            + output_tokens / 1_000_000 * config.PRICE_OUTPUT_PER_M,
            6,
        ),
    }


# ---- تخزين استجابات النماذج (اختياري): نفس الطلب لا يُدفع مرتين ----
_cache_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".llm_cache")


def _cache_key(url: str, body: dict) -> str:
    blob = json.dumps({"url": url, "body": body}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _cache_load(key: str):
    if not config.LLM_CACHE:
        return None
    path = os.path.join(_cache_dir, f"{key}.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _cache_save(key: str, data: dict) -> None:
    if not config.LLM_CACHE:
        return
    os.makedirs(_cache_dir, exist_ok=True)
    with open(os.path.join(_cache_dir, f"{key}.json"), "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False)


class LLMError(RuntimeError):
    """فشل الاتصال بمزوّد الذكاء أو استجابة غير صالحة."""


class TruncatedOutput(RuntimeError):
    """النموذج توقّف عند max_tokens؛ إعادة المحاولة بنفس الطلب لن تفيد."""


class EmptyResponse(RuntimeError):
    """النموذج أعاد رداً فارغاً؛ إعادة الطلب نفسه لن تفيد."""


def _openai_content(content):
    """Convert internal blocks (text/image) to OpenAI chat content parts."""
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text":
            parts.append({"type": "text", "text": block.get("text", "")})
        elif block.get("type") == "image":
            source = block.get("source") or {}
            if source.get("type") == "base64":
                media = source.get("media_type", "image/jpeg")
                parts.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{media};base64,{source.get('data', '')}"},
                })
    return parts


def _message_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    # بعض المزوّدين يعيدون قائمة أجزاء بدل نص واحد.
    if isinstance(content, list):
        return "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return ""


def _post_with_retries(url: str, body: dict, headers: dict):
    """POST with retries on network errors and transient HTTP statuses.

    On 429 the provider's retry-after is honored, otherwise a short backoff.
    """
    last_error = None
    response = None
    for attempt in range(4):
        if attempt:
            delay = 2 * attempt
            if response is not None and response.status_code == 429:
                retry_after = (getattr(response, "headers", None) or {}).get("retry-after")
                try:
                    delay = min(90.0, float(retry_after))
                except (TypeError, ValueError):
                    pass
            time.sleep(delay)
        try:
            response = httpx.post(url, json=body, headers=headers, timeout=config.TIMEOUT)
        except httpx.HTTPError as exc:
            last_error = exc
            response = None
            continue
        if response.status_code in (429, 500, 502, 503, 504):
            last_error = None
            continue
        return response
    if response is not None:
        return response
    raise LLMError(f"تعذر الاتصال بخدمة الذكاء ({url}): {last_error}")


def _response_text(data: dict, max_tokens: int) -> str:
    choices = data.get("choices") or []
    if not choices:
        raise LLMError("استجابة الذكاء بلا choices")
    choice = choices[0]
    if choice.get("finish_reason") == "length":
        raise TruncatedOutput(f"model output truncated at max_tokens={max_tokens}")
    text = _message_text(choice.get("message") or {})
    if not text.strip():
        raise EmptyResponse("model returned an empty response")
    return text


def ask(content, max_tokens=4000, system=None) -> str:
    if config.MAX_OUTPUT_TOKENS and max_tokens > config.MAX_OUTPUT_TOKENS:
        # بعض المزوّدين يرفضون الطلب كلياً إذا تجاوز max_tokens سقفهم.
        max_tokens = config.MAX_OUTPUT_TOKENS
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": _openai_content(content)})

    body = {"model": config.MODEL, "max_tokens": max_tokens, "messages": messages}
    headers = {"Content-Type": "application/json"}
    if config.LLM_API_KEY:
        headers["Authorization"] = f"Bearer {config.LLM_API_KEY}"
    url = f"{config.BASE_URL}/chat/completions"

    key = _cache_key(url, body)
    cached = _cache_load(key)
    if cached is not None:
        return _response_text(cached, max_tokens)

    response = _post_with_retries(url, body, headers)
    if response.status_code >= 400:
        raise LLMError(f"خدمة الذكاء أعادت {response.status_code}: {response.text[:300]}")

    try:
        data = response.json()
    except ValueError as exc:
        raise LLMError("استجابة الذكاء ليست JSON صالحاً") from exc
    _record_usage(data)
    text = _response_text(data, max_tokens)
    _cache_save(key, data)
    return text


def parse_json(text: str):
    text = re.sub(r"```(?:json)?", "", text).strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in model output")
    # أول كائن JSON صالح يكفي؛ بعض النماذج تضيف نصاً أو كائناً ثانياً بعده.
    try:
        value, _end = json.JSONDecoder().raw_decode(text[start:])
        return value
    except json.JSONDecodeError:
        end = text.rfind("}")
        if end <= start:
            raise
        return json.loads(text[start:end + 1])


def ask_json(content, max_tokens=4000, system=None, retries=1):
    last = None
    attempt_content = content
    for attempt in range(retries + 1):
        try:
            return parse_json(ask(attempt_content, max_tokens, system))
        except (ValueError, json.JSONDecodeError) as e:
            last = e
            # تغيير بسيط في الطلب يمنع إعادة نفس الرد السيء من الذاكرة الحرفية.
            base = content if isinstance(content, list) else [{"type": "text", "text": str(content)}]
            attempt_content = [
                *base,
                {"type": "text", "text": f"[محاولة {attempt + 2}] قواعد الإخراج: أعد JSON صالحاً فقط بلا أي نص آخر."},
            ]
    raise RuntimeError(f"model returned invalid JSON: {last}")
