"""Real-chat labeling pack: blind human gold, hash-frozen.

Protocol (v1.26, expert-review fix for "real-chat accuracy
unmeasured"):
1. Sample lines from the operator's own sources locally; anonymize
   emails/phones/urls/ids before anything is written.
2. Machine predictions are computed at pack-build time and stored
   in queue.jsonl, but the labeling deck/CLI shows blind rows only
   (id + line). Predictions are never shown to the labeler.
3. The pack is hash-frozen: manifest.json carries sha256 of queue
   and blind files. Scoring refuses a pack whose hash changed
   after labeling started (no silent re-sampling to flatter).
4. Scoring reports precision/recall/exact with Wilson 95%
   confidence intervals; n is always printed. No labels are ever
   fabricated: an unlabeled pack scores as n=0, unmeasured.
The pack itself is private operator data; only this code and
anonymized aggregate scores belong in a public repo.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import random
import re
from pathlib import Path

from .core import RuleExtractor

KINDS = ("action", "decision", "question", "risk", "commitment",
         "watchlist", "none")

# Display labels for the deck UI. Internal label values stay KINDS.
KIND_LABELS_JA = {
    "action": "行動",
    "decision": "決定",
    "question": "質問",
    "risk": "リスク",
    "commitment": "約束",
    "watchlist": "監視",
    "none": "なし",
}

_ANON = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"https?://\S+"), "[url]"),
    (re.compile(r"\+?\d[\d\s-]{7,}\d"), "[number]"),
    (re.compile(r"\b\d{6,}\b"), "[id]"),
]


def anonymize(line):
    out = str(line)
    for rx, rep in _ANON:
        out = rx.sub(rep, out)
    return out.strip()


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def build_pack(lines, n=300, seed=20261212, extractor=None):
    """Return (queue_rows, blind_rows, manifest). Deterministic
    sample; lines anonymized and de-duplicated before sampling."""
    seen, clean = set(), []
    for line in lines:
        a = anonymize(line)
        if len(a) < 8 or a in seen:
            continue
        seen.add(a)
        clean.append(a)
    rng = random.Random(seed)
    rng.shuffle(clean)
    sample = clean[:n]
    extractor = extractor or RuleExtractor()
    queue, blind = [], []
    for i, line in enumerate(sample):
        rid = f"lc-{i:04d}-{_sha(line)[:8]}"
        found = extractor.extract(line)
        predicted = found[0].kind if found else None
        queue.append({"id": rid, "line": line,
                      "predicted": predicted})
        blind.append({"id": rid, "line": line})
    manifest = {
        "protocol": "blind-human-gold-v1",
        "n_requested": n, "n_lines": len(queue),
        "seed": seed,
        "queue_sha256": _sha(json.dumps(queue, ensure_ascii=False,
                                        sort_keys=True)),
        "blind_sha256": _sha(json.dumps(blind, ensure_ascii=False,
                                        sort_keys=True)),
        "labels_fabricated": 0,
        "note": "predictions hidden from labeler; score refuses "
                "hash-mismatched packs",
    }
    return queue, blind, manifest


def write_pack(out_dir, queue, blind, manifest):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "queue.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n"
                for r in queue), encoding="utf-8")
    (out / "blind.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n"
                for r in blind), encoding="utf-8")
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    (out / "deck.html").write_text(deck_html(blind), encoding="utf-8")
    (out / "README.md").write_text(
        "# ラベリング用パック（非公開）\n\n"
        "deck.html を開き、1行ずつ読んで種類を選んでください。"
        "迷ったら「なし」で大丈夫です。全部やらなくても、"
        "途中までの書き出しで測定できます。\n"
        "種類: " + "・".join(KIND_LABELS_JA[k] for k in KINDS) +
        "。\n機械の予測は queue.jsonl にあり、"
        "ラベリング前に開かないでください。"
        "マニフェストのハッシュでこのパックは凍結されており、"
        "変更されたパックは採点されません。\n", encoding="utf-8")
    return out


def deck_html(blind):
    """Swipe-style blind deck: line + kind buttons, exports gold
    JSONL via download. No predictions anywhere in the file.
    UI text is Japanese; internal label values stay KINDS."""
    data = json.dumps(blind, ensure_ascii=False)
    buttons = "".join(
        f'<button onclick="label(\'{k}\')">{KIND_LABELS_JA[k]}</button>'
        for k in KINDS)
    return f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8">
<title>ラベリング</title><style>
body{{font-family:sans-serif;max-width:720px;margin:40px auto;padding:0 16px}}
#line{{font-size:20px;min-height:90px;border:1px solid #ccc;border-radius:12px;padding:20px}}
button{{margin:4px;padding:10px 14px;font-size:15px}}</style></head><body>
<p>1行ずつ読んで、種類を選んでください。迷ったら「なし」で大丈夫です。
全部やらなくても、途中までの書き出しで測定できます。</p>
<p id="prog"></p><div id="line"></div><p>{buttons}</p>
<button onclick="back()">1つ戻る</button>
<button onclick="download()">結果を書き出す（gold.jsonl）</button>
<script>
const rows={data};let i=0;const gold=[];
function show(){{document.getElementById('prog').textContent=
 Math.min(i+1,rows.length)+' / '+rows.length+'（予測は非表示）';
 document.getElementById('line').textContent=
 i<rows.length?rows[i].line:'終わりです。「結果を書き出す」を押してください。';}}
function label(k){{if(i>=rows.length)return;
 gold.push({{id:rows[i].id,line:rows[i].line,gold:k}});i++;show();}}
function back(){{if(i===0)return;i--;gold.pop();show();}}
function download(){{const b=new Blob([gold.map(r=>JSON.stringify(r)).join('\\n')+'\\n'],
 {{type:'application/json'}});const a=document.createElement('a');
 a.href=URL.createObjectURL(b);a.download='gold.jsonl';a.click();}}
show();</script></body></html>"""


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def score_pack(queue, gold, manifest=None):
    """Precision/recall/exact with Wilson 95% CIs. Refuses when the
    queue no longer matches the frozen manifest hash."""
    if manifest is not None:
        actual = _sha(json.dumps(queue, ensure_ascii=False,
                                 sort_keys=True))
        if actual != manifest.get("queue_sha256"):
            raise ValueError(
                "pack hash mismatch: queue changed after freeze; "
                "refusing to score a re-sampled pack")
    pred = {r["id"]: (r.get("predicted") or "none") for r in queue}
    tp = fp = fn = exact = 0
    for r in gold:
        g, p = r["gold"], pred.get(r["id"], "none")
        exact += g == p
        if g != "none" and p == g:
            tp += 1
        elif p != "none" and p != g:
            fp += 1
        if g != "none" and p != g:
            fn += 1
    n = len(gold)
    return {
        "n_gold": n,
        "status": "measured" if n else "unmeasured (no human labels)",
        "exact_match": exact,
        "exact_rate": round(exact / n, 4) if n else None,
        "exact_ci95": wilson(exact, n),
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "precision_ci95": wilson(tp, tp + fp),
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "recall_ci95": wilson(tp, tp + fn),
        "tp": tp, "fp": fp, "fn": fn,
    }
