"""Generate 1,000,000 labeled lines locally, no API spend.

Extends scale_pipeline.py (EN/JA prototype) and reuses the disjoint-form
templates from multilingual_generate.py (EN/AR/ZH/FR/ES), adding JA with
the same structure: tuning and holdout use disjoint template forms AND
disjoint topics, so holdout scores measure wording generalization, not
memorized forms.

Labels known by construction: action/decision/question/risk/commitment/
watch/negative, each with a confidence weight and source="template".
The dataset itself is private/local (default ~/workspace/pilot/data/
thought-scale-1m/); only this generator and aggregate results are
published. Template data is easier than natural chat: scores on it are
an upper bound / regression layer, not field accuracy. A small human-
labeled gold set remains the quality gate.

Run: python3 eval/thought_scale_1m.py [--lines 1000000] [--out DIR]
Writes labeled-1m.jsonl.gz + manifest.json in DIR, and aggregate
results to eval/thought-scale-1m-results.json.
"""
import argparse
import collections
import gzip
import hashlib
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from chief.core import RuleExtractor  # noqa: E402
from multilingual_generate import TEMPLATES as ML_TEMPLATES  # noqa: E402
from multilingual_generate import TOPICS as ML_TOPICS  # noqa: E402

LANGS = ["en", "ja", "ar", "zh", "fr", "es"]
TYPES = ["action", "decision", "question", "risk", "commitment",
         "watch", "negative"]
HOLDOUT_FRACTION = 0.2
SEED = 20261212

# JA templates/topics in the same disjoint-form structure.
JA_TOPICS = (["予算案", "採用計画", "出荷日程", "供給業者契約", "公開チェックリスト",
              "価格ページ", "支援当番表", "データ移行", "事務所移転", "研修日程",
              "監査報告書", "ロードマップ見直し"],
             ["請求書一式", "デザイン案", "サーバー更新", "提携合意", "販促資料",
              "品質確認周期", "出張規程", "在庫棚卸し", "実演台本", "安全点検",
              "導入案内", "売上予測"])
JA_TEMPLATES = {
    "action": (["金曜までに{t}を確認してください。", "アクション: 今日{t}を更新する。"],
               ["{t}をチームに送ってください。", "今日{t}をチェックできますか？"]),
    "decision": (["決定: {t}を承認しました。", "{t}を進めることに決めました。"],
                 ["{t}を進めることで合意しました。", "{t}の最終決定が確定しました。"]),
    "question": (["{t}はいつ準備できますか？", "質問: {t}の担当は誰ですか？"],
                 ["{t}の状況は分かっていますか？", "{t}を止めているものは何ですか？"]),
    "risk": (["リスク: {t}が1週間遅れる可能性があります。", "懸念: {t}が期限に間に合わないかもしれません。"],
             ["{t}が審査を通らないリスクがあります。", "{t}が公開全体を遅らせるかもしれません。"]),
    "commitment": (["木曜までに{t}を終わらせます。", "{t}の納品を約束します。"],
                   ["明日までに{t}を仕上げることを約束します。", "明日{t}を準備します。"]),
    "watchlist": (["監視: 今週の{t}の指標。", "公開後に{t}を監視しましょう。"],
                  ["{t}を毎日追いましょう。", "当面{t}に目を配ってください。"]),
    None: (["{t}の更新ありがとうございます！", "皆さん{t}お疲れさまでした。"],
           ["{t}の会議は楽しかったです。", "{t}の議論の後に昼食はどうですか？"]),
}

TOPICS = dict(ML_TOPICS, ja=JA_TOPICS)
TEMPLATES = dict(ML_TEMPLATES, ja=JA_TEMPLATES)
# Map published label names to template/extractor kind names.
KIND_OF = {"watch": "watchlist", "negative": None}

OWNERS = [f"Owner{i}" for i in range(200)]
DATES = [f"{y}-{m:02d}-{d:02d}" for y in (2026, 2027)
         for m in range(1, 13) for d in range(1, 29)]
SUFFIXES = [" [owner: {o}; date: {d}]", " (owner {o}, {d})",
            " — {o}, {d}", " [{o} / {d}]"]


def allocate(total):
    """Exact per-(lang,type,split) counts, equal lang/type, 80/20 split."""
    cells = [(lang, typ, split) for lang in LANGS for typ in TYPES
             for split in ("tuning", "holdout")]
    weights = {c: (HOLDOUT_FRACTION if c[2] == "holdout"
                   else 1 - HOLDOUT_FRACTION) / (len(LANGS) * len(TYPES))
               for c in cells}
    counts = {c: int(total * weights[c]) for c in cells}
    remainder = total - sum(counts.values())
    by_frac = sorted(cells, key=lambda c: -(total * weights[c] - counts[c]))
    for c in by_frac[:remainder]:
        counts[c] += 1
    assert sum(counts.values()) == total
    return counts


def generate(total, out_path):
    rng = random.Random(SEED)
    counts = allocate(total)
    seen = set()
    attempts = duplicates = 0
    dist = collections.Counter()
    start = time.perf_counter()
    with gzip.open(out_path, "wt", encoding="utf-8", compresslevel=6) as fh:
        for (lang, typ, split), n in counts.items():
            si = 0 if split == "tuning" else 1
            forms = TEMPLATES[lang][KIND_OF.get(typ, typ)][si]
            topics = TOPICS[lang][si]
            made = 0
            while made < n:
                attempts += 1
                fi = rng.randrange(len(forms))
                text = forms[fi].format(t=rng.choice(topics))
                text += rng.choice(SUFFIXES).format(
                    o=rng.choice(OWNERS), d=rng.choice(DATES))
                h = hashlib.sha256(text.encode()).digest()
                if h in seen:
                    duplicates += 1
                    continue
                seen.add(h)
                # Construction confidence: marker-like first form higher.
                conf = 0.95 if (":" in forms[fi] or "：" in forms[fi]) else 0.85
                if split == "holdout":
                    conf -= 0.05
                fh.write(json.dumps(
                    {"text": text, "label": typ, "lang": lang,
                     "confidence": round(conf, 2), "source": "template",
                     "split": split,
                     "form_id": f"{lang}:{typ}:{split}:{fi}"},
                    ensure_ascii=False) + "\n")
                dist[(lang, typ, split)] += 1
                made += 1
    return {"attempts": attempts, "duplicates": duplicates,
            "duplicate_rate": round(duplicates / attempts, 6),
            "seconds": round(time.perf_counter() - start, 2),
            "distribution": {f"{l}/{t}/{s}": dist[(l, t, s)]
                             for l in LANGS for t in TYPES
                             for s in ("tuning", "holdout")}}


def eval_holdout_sample(path, sample=5000):
    """Reservoir-sample holdout lines, run the rule extractor."""
    rng = random.Random(SEED + 1)
    reservoir, seen_holdout = [], 0
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            if row["split"] != "holdout":
                continue
            seen_holdout += 1
            if len(reservoir) < sample:
                reservoir.append(row)
            else:
                j = rng.randrange(seen_holdout)
                if j < sample:
                    reservoir[j] = row
    extractor = RuleExtractor()
    tp = fp = fn = correct = 0
    per_lang = collections.defaultdict(lambda: [0, 0])
    per_type = collections.defaultdict(lambda: [0, 0])
    for row in reservoir:
        gold = KIND_OF.get(row["label"], row["label"])
        found = extractor.extract(row["text"])
        pred = found[0].kind if found else None
        correct += int(pred == gold)
        if gold is not None and pred == gold:
            tp += 1
        if pred is not None and pred != gold:
            fp += 1
        if gold is not None and pred != gold:
            fn += 1
        per_lang[row["lang"]][0] += int(pred == gold)
        per_lang[row["lang"]][1] += 1
        per_type[row["label"]][0] += int(pred == gold)
        per_type[row["label"]][1] += 1
    return {
        "sample": len(reservoir), "holdout_total": seen_holdout,
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "accuracy": round(correct / len(reservoir), 4),
        "tp": tp, "fp": fp, "fn": fn,
        "accuracy_by_lang": {k: round(v[0] / v[1], 4)
                             for k, v in sorted(per_lang.items())},
        "accuracy_by_type": {k: round(v[0] / v[1], 4)
                             for k, v in sorted(per_type.items())},
        "caveat": "Template-generated holdout (disjoint forms/topics, "
                  "but template-easy): upper bound, not field accuracy. "
                  "Real-chat extraction remains unmeasured.",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", type=int, default=1_000_000)
    ap.add_argument("--out", default=str(
        Path.home() / "workspace/pilot/data/thought-scale-1m"))
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    data_path = out_dir / "labeled-1m.jsonl.gz"

    gen = generate(args.lines, data_path)

    # Verify: exact count, sha256 of compressed file, size.
    sha = hashlib.sha256()
    with open(data_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
    line_count = 0
    with gzip.open(data_path, "rt", encoding="utf-8") as fh:
        for _ in fh:
            line_count += 1
    assert line_count == args.lines, (line_count, args.lines)

    ev = eval_holdout_sample(data_path)
    by_lang = collections.Counter()
    by_type = collections.Counter()
    by_split = collections.Counter()
    for key, n in gen["distribution"].items():
        lang, typ, split = key.split("/")
        by_lang[lang] += n
        by_type[typ] += n
        by_split[split] += n
    manifest = {
        "lines": line_count, "file": data_path.name,
        "bytes_compressed": data_path.stat().st_size,
        "sha256_gz": sha.hexdigest(),
        "seed": SEED, "source": "template", "api_spend_usd": 0,
        "attempts": gen["attempts"], "duplicates_rejected": gen["duplicates"],
        "duplicate_rate": gen["duplicate_rate"],
        "generation_seconds": gen["seconds"],
        "by_lang": dict(sorted(by_lang.items())),
        "by_type": dict(sorted(by_type.items())),
        "by_split": dict(sorted(by_split.items())),
        "distribution": gen["distribution"],
        "holdout_eval_sample": ev,
        "storage": "private local only; not published to GitHub",
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    results = {k: manifest[k] for k in
               ("lines", "bytes_compressed", "sha256_gz", "seed",
                "api_spend_usd", "duplicate_rate", "generation_seconds",
                "by_lang", "by_type", "by_split", "holdout_eval_sample")}
    results["generator"] = "starter/eval/thought_scale_1m.py"
    results["storage"] = manifest["storage"]
    (Path(__file__).resolve().parent /
     "thought-scale-1m-results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
