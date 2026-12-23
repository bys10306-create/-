"""منهج دراسي محلي: تحميل الكتب وتقسيمها واسترجاع المقتطفات الأقرب للسؤال.

بلا نماذج إضافية: تقسيم نصي + BM25 مع تطبيع عربي.
المقتطفات تدخل خطوة التصحيح فقط (مثل الإجابة النموذجية)، ولا تدخل خطوة قراءة الخط.
"""
import os
import re
from math import log

from . import config

_DIACRITICS = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0670\u0640]")
_NORMALIZE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_TOKEN = re.compile(r"[0-9a-zA-Z\u0600-\u06FF]+")

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150

_cache = {"signature": None, "chunks": [], "docs": None, "doc_freq": None}


def normalize(text: str) -> str:
    text = _DIACRITICS.sub("", str(text).lower())
    return text.translate(_NORMALIZE)


def tokenize(text: str) -> list:
    return _TOKEN.findall(normalize(text))


def _chunks_from_text(text: str, source: str) -> list:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()] or [text]
    chunks: list = []
    buffer = ""
    for para in paragraphs:
        if len(buffer) + len(para) + 2 <= CHUNK_SIZE:
            buffer = f"{buffer}\n{para}".strip() if buffer else para
            continue
        if buffer:
            chunks.append(buffer)
        while len(para) > CHUNK_SIZE:
            chunks.append(para[:CHUNK_SIZE])
            para = para[CHUNK_SIZE - CHUNK_OVERLAP:]
        buffer = para
    if buffer:
        chunks.append(buffer)
    return [{"source": source, "text": chunk} for chunk in chunks]


def _text_files(directory: str) -> list:
    found = []
    if not os.path.isdir(directory):
        return found
    for root, _dirs, files in os.walk(directory):
        for name in sorted(files):
            if name.lower().endswith((".txt", ".md")):
                found.append(os.path.join(root, name))
    return found


def load(directory: str | None = None) -> list:
    """Chunks of every curriculum text file, cached until the files change."""
    directory = directory or config.CURRICULUM_DIR
    paths = _text_files(directory)
    signature = (os.path.abspath(directory), tuple((p, os.path.getmtime(p)) for p in paths))
    if _cache["signature"] != signature:
        chunks: list = []
        for path in paths:
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError:
                continue
            chunks.extend(_chunks_from_text(text, os.path.relpath(path, directory)))
        _cache["chunks"] = chunks
        _cache["docs"] = None
        _cache["doc_freq"] = None
        _cache["signature"] = signature
    return _cache["chunks"]


def _index(chunks: list):
    """Tokenized chunks + document frequencies, computed once per file set."""
    if _cache["docs"] is None or len(_cache["docs"]) != len(chunks):
        docs = [tokenize(chunk["text"]) for chunk in chunks]
        doc_freq: dict = {}
        for tokens in docs:
            for term in set(tokens):
                doc_freq[term] = doc_freq.get(term, 0) + 1
        _cache["docs"] = docs
        _cache["doc_freq"] = doc_freq
    return _cache["docs"], _cache["doc_freq"]


def retrieve(query: str, k: int = 3, directory: str | None = None) -> list:
    """Top-k curriculum chunks for a query, best first (BM25)."""
    chunks = load(directory)
    query_terms = set(tokenize(query))
    if not chunks or not query_terms:
        return []
    docs, doc_freq = _index(chunks)
    total = len(docs)
    avg_len = sum(len(doc) for doc in docs) / total or 1.0
    scored = []
    for index, tokens in enumerate(docs):
        if not tokens:
            continue
        freqs: dict = {}
        for token in tokens:
            freqs[token] = freqs.get(token, 0) + 1
        score = 0.0
        for term in query_terms:
            freq = freqs.get(term)
            if not freq:
                continue
            df = doc_freq.get(term, 0)
            idf = log(1 + (total - df + 0.5) / (df + 0.5))
            denom = freq + 1.2 * (1 - 0.75 + 0.75 * len(tokens) / avg_len)
            score += idf * freq * 2.2 / denom
        if score > 0:
            scored.append((score, index))
    scored.sort(reverse=True)
    return [{**chunks[index], "score": round(score, 3)} for score, index in scored[:k]]
