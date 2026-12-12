#!/usr/bin/env python3
"""Generate labeled human-dimensions dataset (synthetic templates +
general-knowledge registry). Private output; publish aggregates only.
Template accuracy is a ceiling, not natural-language competence."""
import argparse, hashlib, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "modules"))
import human_dimensions as hd

def rows():
    out = []
    for kind, per_lang in hd.TEMPLATES.items():
        for lang, text in per_lang.items():
            pred, conf = hd.classify_kind(text, lang)
            out.append({"text": text, "language": lang, "kind": kind,
                        "predicted_kind": pred, "confidence": conf,
                        "labels": {"type": kind, "domain": "language", "risk": "low"},
                        "weight": 0.8, "source": "synthetic-template",
                        "split": "holdout" if hashlib.sha256(text.encode()).digest()[0] % 5 == 0 else "tuning"})
    for c in hd.countries():
        out.append({"text": f"{c['country']}: {c['culture_customs']}",
                    "language": c["languages"][0] if c["languages"] else "",
                    "kind": "watchlist", "country": c["country"], "region": c["region"],
                    "religions": c["religions"], "languages": c["languages"],
                    "labels": {"type": "watchlist", "domain": "culture", "risk": "stereotype-if-applied-to-individual"},
                    "weight": 0.5, "source": c["source"], "uncertainty": c["uncertainty"],
                    "split": "registry"})
    for rel, info in hd.RELIGIONS.items():
        out.append({"text": f"{rel}: holidays {', '.join(info['holidays'])}; {info['etiquette']}",
                    "kind": "watchlist", "religion": rel,
                    "labels": {"type": "watchlist", "domain": "religion", "risk": "sensitive-non-inference"},
                    "weight": 0.5, "source": "general-knowledge-registry",
                    "uncertainty": "high; verify dates yearly", "split": "registry"})
    for group, names in (("discipline", hd.DISCIPLINES), ("domain", hd.DOMAINS)):
        for n in names:
            out.append({"text": f"{group} {n}: state premises, what would falsify the claim, primary sources.",
                        "kind": "question", group: n,
                        "labels": {"type": "question", "domain": group, "risk": "low"},
                        "weight": 0.6, "source": "synthetic-eval-question", "split": "tuning"})
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True)
    a = ap.parse_args(); data = rows()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        for r in data: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    templ = [r for r in data if r["source"] == "synthetic-template"]
    acc = sum(r["predicted_kind"] == r["kind"] for r in templ) / len(templ)
    agg = {"rows": len(data), "counts": hd.counts(),
           "template_rows": len(templ), "template_accuracy_ceiling": round(acc, 3),
           "sha256": hashlib.sha256(open(a.out, "rb").read()).hexdigest()}
    print(json.dumps(agg, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
