"""قياس جودة القراءة مقابل تفريغ المدرس.

python -m scripts.eval_wer result.json teacher.txt

يطبع: WER الكلي، ودقة الكلمات حسب مصدرها (read / inferred / needs_review)،
ليساعدك على ضبط CONF_THRESHOLD. اجمع عدة أوراق بتشغيله على كل ورقة.
"""
import json
import re
import sys

DIAC = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def norm(w: str) -> str:
    w = DIAC.sub("", w)
    w = re.sub("[أإآ]", "ا", w)
    return re.sub(r"[^\w]", "", w)


def align(ref, hyp):
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c = 0 if ref[i - 1] == hyp[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c)
    i, j, pairs = n, m, {}
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            pairs[j - 1] = ref[i - 1]
            i, j = i - 1, j - 1
        elif j > 0 and d[i][j] == d[i][j - 1] + 1:
            pairs[j - 1] = None
            j -= 1
        else:
            i -= 1
    return d[n][m], pairs


def main(result_path, truth_path):
    res = json.load(open(result_path, encoding="utf-8"))
    ref = [norm(w) for w in open(truth_path, encoding="utf-8").read().split()]
    ref = [w for w in ref if w]
    hyp_words = [w for ln in res["transcript"] for w in ln["words"]]
    hyp = [norm(w["text"]) for w in hyp_words]

    dist, pairs = align(ref, hyp)
    print(f"WER الكلي: {dist / max(len(ref), 1):.1%}  (كلمات المدرس: {len(ref)})")

    by = {}
    for idx, w in enumerate(hyp_words):
        ok = pairs.get(idx) == hyp[idx]
        t = by.setdefault(w["source"], [0, 0])
        t[0] += ok
        t[1] += 1
    for src, (ok, tot) in by.items():
        print(f"  {src:13} دقة {ok / tot:.1%}  ({ok}/{tot})")


if __name__ == "__main__":
    main(*sys.argv[1:3])
