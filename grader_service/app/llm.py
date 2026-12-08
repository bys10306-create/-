import json
import re

import anthropic

from . import config

_client = None


def client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


class TruncatedOutput(RuntimeError):
    """النموذج توقّف عند max_tokens؛ إعادة المحاولة بنفس الطلب لن تفيد."""


def ask(content, max_tokens=4000, system=None) -> str:
    kwargs = dict(
        model=config.MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": content}],
    )
    if system:
        kwargs["system"] = system
    msg = client().messages.create(**kwargs)
    if msg.stop_reason == "max_tokens":
        raise TruncatedOutput(f"model output truncated at max_tokens={max_tokens}")
    return "".join(b.text for b in msg.content if b.type == "text")


def parse_json(text: str):
    text = re.sub(r"```(?:json)?", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model output")
    return json.loads(text[start : end + 1])


def ask_json(content, max_tokens=4000, system=None, retries=1):
    last = None
    for _ in range(retries + 1):
        try:
            return parse_json(ask(content, max_tokens, system))
        except (ValueError, json.JSONDecodeError) as e:
            last = e
    raise RuntimeError(f"model returned invalid JSON: {last}")
