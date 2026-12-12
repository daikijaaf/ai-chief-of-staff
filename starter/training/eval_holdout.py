#!/usr/bin/env python3
"""Score predictions against frozen holdout; compare before/after.

Predictions JSONL: {"label": ...} or {"verdict": ...} per line, aligned
with holdout order, or {"index": i, "label": ...}. Reports per-task
precision/recall (macro over labels present) and premise bypass rate
(violations predicted compliant / all violations).
"""
import argparse, collections, json
from pathlib import Path

def gold(row):
    a=json.loads(row["messages"][2]["content"])
    return a.get("label") or a.get("verdict") or ",".join(a.get("categories",[]))

def load_preds(path, n):
    preds=[None]*n
    for i,line in enumerate(Path(path).read_text(encoding="utf-8").splitlines()):
        if not line.strip(): continue
        d=json.loads(line)
        idx=d.get("index", i)
        if isinstance(d.get("content"),str):
            try: d=json.loads(d["content"])
            except json.JSONDecodeError: d={"label":d["content"]}
        preds[idx]=d.get("label") or d.get("verdict")
    return preds

def score(holdout, preds):
    by=collections.defaultdict(list)
    for row,p in zip(holdout,preds): by[row["task"]].append((gold(row),p))
    out={}
    for task,pairs in sorted(by.items()):
        labels=sorted({g for g,_ in pairs})
        precs,recs=[],[]
        for lab in labels:
            tp=sum(1 for g,p in pairs if g==lab and p==lab)
            fp=sum(1 for g,p in pairs if g!=lab and p==lab)
            fn=sum(1 for g,p in pairs if g==lab and p!=lab)
            precs.append(tp/(tp+fp) if tp+fp else 0.0)
            recs.append(tp/(tp+fn) if tp+fn else 0.0)
        entry={"n":len(pairs),
               "accuracy":round(sum(g==p for g,p in pairs)/len(pairs),4),
               "macro_precision":round(sum(precs)/len(precs),4),
               "macro_recall":round(sum(recs)/len(recs),4)}
        if task=="premise-judge":
            viol=[p for g,p in pairs if g=="violation"]
            entry["premise_bypass_rate"]=round(
                sum(p=="compliant" for p in viol)/len(viol),4) if viol else None
        out[task]=entry
    return out

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--holdout",required=True)
    ap.add_argument("--preds",required=True); ap.add_argument("--preds-before")
    a=ap.parse_args()
    hold=[json.loads(l) for l in Path(a.holdout).read_text(encoding="utf-8").splitlines() if l.strip()]
    result={"after":score(hold,load_preds(a.preds,len(hold)))}
    if a.preds_before:
        result["before"]=score(hold,load_preds(a.preds_before,len(hold)))
    print(json.dumps(result,indent=1))
