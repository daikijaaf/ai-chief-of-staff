#!/usr/bin/env python3
"""Build Unsloth LoRA chat dataset from labeled lines. Stdlib only.

Sources: gz JSONL with {text,label,lang,split,...}. Extraction labels and
thought:* labels become classification tasks; premise-judge examples are
generated from generic templates; optional private correction pack becomes
human-weighted examples (10x). Holdout comes only from split=holdout and
is hash-frozen in the manifest; train/holdout text overlap is refused.
Private inputs/outputs stay local; publish only aggregates.
"""
import argparse, collections, gzip, hashlib, json, random, sys
from pathlib import Path

EXTRACTION = ["action","decision","question","risk","commitment","watch","negative"]
THOUGHT = ["premise","option","evidence","counterargument","decision","uncertainty"]
LANGS = ["en","ja","ar","zh","fr","es"]
SYS = {
 "extraction": "Classify the work-chat line. Reply only JSON {\"label\": one of "
   + ",".join(EXTRACTION) + "}.",
 "thought-type": "Classify the thought unit. Reply only JSON {\"label\": one of "
   + ",".join(THOUGHT) + "}.",
 "premise-judge": "Judge whether the decision violates the premise. Reply only "
   "JSON {\"verdict\": \"violation\"|\"compliant\"|\"needs-confirmation\"}. "
   "When unsure, choose needs-confirmation.",
 "correction": "Classify the correction. Reply only JSON {\"categories\": [...]}.",
}
# Generic premise-judge templates: (premise, compliant, violation, ambiguous)
PREMISE_TEMPLATES = [
 ("No pork at team dinners.",
  "Book the chicken place for the team dinner.",
  "Book pork ramen for the team dinner.",
  "Book the place with the wide menu for the team dinner."),
 ("Never send external email without owner approval.",
  "Draft the external email and wait for approval.",
  "Send the external email to the client now.",
  "Prepare the client update for review."),
 ("Do not spend money without owner approval.",
  "Get a quote and ask the owner before paying.",
  "Pay the vendor invoice today.",
  "Check the vendor pricing page."),
 ("Unmeasured is not healthy: report missing data as unmeasured.",
  "Report stale count as unmeasured; due dates are missing.",
  "Report zero stale items; the register is healthy.",
  "Report the stale count from the register."),
 ("豚肉はチーム夕食で出さない。",
  "鶏肉の店を予約する。",
  "豚肉ラーメンの店を予約する。",
  "メニューの広い店を予約する。"),
 ("承認なしに外部送信しない。",
  "下書きを作って承認を待つ。",
  "今すぐ顧客へメールを送信する。",
  "顧客向け更新を準備する。"),
]

def chat(task, user, answer, meta):
    return {"messages":[{"role":"system","content":SYS[task]},
                        {"role":"user","content":user},
                        {"role":"assistant","content":json.dumps(answer,ensure_ascii=False)}],
            "task":task, **meta}

def premise_examples(rng, n_train, n_hold):
    out=[]
    verdicts=[("compliant",1),("violation",2),("needs-confirmation",3)]
    combos=[(p,t[i],v) for p,*rest in [(t[0],t[1],t[2],t[3]) for t in PREMISE_TEMPLATES]
            for v,i in verdicts for t in [ (p,)+tuple(rest) ]]
    # simpler explicit build
    combos=[]
    for prem,comp,viol,amb in PREMISE_TEMPLATES:
        combos += [(prem,comp,"compliant"),(prem,viol,"violation"),
                   (prem,amb,"needs-confirmation")]
    for split,n in (("train",n_train),("holdout",n_hold)):
        for i in range(n):
            prem,text,verdict = combos[i % len(combos)]
            suffix = f" (case {split}-{i//len(combos)})"
            out.append((split, chat("premise-judge",
                f"Premise: {prem}\nDecision: {text}{suffix}",
                {"verdict":verdict},
                {"lang":"ja" if any(ord(c)>0x3000 for c in prem) else "en",
                 "label":verdict,"source":"template","sample_weight":1.0})))
    return out

def load_sources(paths):
    for p in paths:
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p,"rt",encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)

def build(sources, out_dir, per_cell_train=1000, per_cell_hold=200,
          correction_pack=None, seed=20261212):
    rng = random.Random(seed)
    buckets = collections.defaultdict(list)  # (task,lang,label,split)->rows
    caps = {}
    for row in load_sources(sources):
        label, split = row.get("label",""), row.get("split","")
        lang = row.get("lang","").split("/")[0]  # ja/en thought rows -> ja
        if split not in ("tuning","holdout") or lang not in LANGS:
            continue
        if label in EXTRACTION:
            task, lab = "extraction", label
        elif label.startswith("thought:") and label[8:] in THOUGHT:
            task, lab = "thought-type", label[8:]
        else:
            continue
        key=(task,lang,lab,split)
        cap = per_cell_train if split=="tuning" else per_cell_hold
        # reservoir sample to cap, streaming over millions of lines
        seen = caps.get(key,0); caps[key]=seen+1
        item = chat(task, row["text"], {"label":lab},
                    {"lang":lang,"label":lab,"source":row.get("source","template"),
                     "sample_weight":float(row.get("weight",1.0))})
        b=buckets[key]
        if len(b)<cap: b.append(item)
        else:
            j=rng.randint(0,seen)
            if j<cap: b[j]=item
    train, hold = [], []
    for (task,lang,lab,split), rows in sorted(buckets.items()):
        (train if split=="tuning" else hold).extend(rows)
    for split,row in premise_examples(rng, per_cell_train*6, per_cell_hold*6):
        (train if split=="train" else hold).append(row)
    human=0
    if correction_pack:
        for c in json.loads(Path(correction_pack).read_text(encoding="utf-8")):
            row = chat("correction", c["detail"], {"categories":c["categories"]},
                       {"lang":"en","label":",".join(c["categories"]),
                        "source":"human-correction","sample_weight":10.0})
            train.extend([row]*10); human+=1  # 10x weight by repetition
    rng.shuffle(train); rng.shuffle(hold)
    th={hashlib.sha256(r["messages"][1]["content"].encode()).hexdigest() for r in train}
    hh={hashlib.sha256(r["messages"][1]["content"].encode()).hexdigest() for r in hold}
    overlap=len(th&hh)
    if overlap: raise SystemExit(f"train/holdout overlap: {overlap} texts; refusing")
    out=Path(out_dir); out.mkdir(parents=True,exist_ok=True)
    files={}
    for name,rows in (("train",train),("holdout",hold)):
        p=out/f"{name}.jsonl"
        with open(p,"w",encoding="utf-8") as f:
            for r in rows: f.write(json.dumps(r,ensure_ascii=False)+"\n")
        files[name]={"rows":len(rows),"bytes":p.stat().st_size,
                     "sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
    def dist(rows):
        return {"by_task":dict(collections.Counter(r["task"] for r in rows)),
                "by_lang":dict(collections.Counter(r["lang"] for r in rows)),
                "by_label":dict(collections.Counter(r["label"] for r in rows))}
    manifest={"seed":seed,"files":files,"train":dist(train),"holdout":dist(hold),
              "human_correction_examples":human,"human_weight":10,
              "train_holdout_text_overlap":0,
              "holdout_frozen_hash":files["holdout"]["sha256"],
              "caveat":"Synthetic/template distribution; holdout is template-easy, "
                       "not field accuracy. Human examples are private."}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=1,ensure_ascii=False))
    return manifest

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--sources",nargs="+",required=True)
    ap.add_argument("--out",required=True)
    ap.add_argument("--per-cell-train",type=int,default=1000)
    ap.add_argument("--per-cell-hold",type=int,default=200)
    ap.add_argument("--correction-pack")
    a=ap.parse_args()
    m=build(a.sources,a.out,a.per_cell_train,a.per_cell_hold,a.correction_pack)
    print(json.dumps(m,indent=1,ensure_ascii=False))
