"""Mass-produce labeled data + backtest rounds, no API spend.

Rounds focus weak areas measured on the 1M set (JA accuracy 0.353,
question 0.164): Japanese natural phrasing, question forms in all
languages, and thought-level units (premise/option/evidence/
counterargument/decision/uncertainty) with labels+weights.

Discipline: tuning/holdout forms AND topics are disjoint per round;
each round's holdout is frozen (hash in manifest) and never used for
pattern fixes -- fixes come from tuning misses only. Datasets are
private/local (~/workspace/pilot/data/mass-produce/); only this
generator and aggregate results are published. Template data is
easier than natural chat: scores are an upper bound/regression
layer, not field accuracy.

Run: python3 eval/mass_produce.py --round 1|2|3|all
"""
import argparse, collections, gzip, hashlib, json, random, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chief.core import RuleExtractor  # noqa: E402

OUT = Path.home() / "workspace/pilot/data/mass-produce"
KIND = {"watch": "watchlist", "negative": None}

JA_TOPICS = (["予算案","採用計画","出荷日程","供給業者契約","公開チェックリスト","価格ページ","支援当番表","データ移行","事務所移転","研修日程","監査報告書","ロードマップ","請求書","デザイン案","サーバー更新","提携合意","販促資料","品質確認","出張規程","在庫棚卸し"],
             ["実演台本","安全点検","導入案内","売上予測","契約書","議事録","見積書","納品書","発注書","提案書","報告書","申請書","仕様書","手順書","計画書","予算表","工程表","組織図","名簿","台帳"])
# Round forms: (tuning forms, holdout forms) per kind, JA natural.
R1_JA = {
 "action": (["{t}を確認しておいてください。","{t}の対応をお願いします。","今日中に{t}を送っておいて。"],
            ["{t}、今日中に見ておいてもらえる？","{t}の更新、頼めますか。","{t}をチームに共有しておいてください。"]),
 "decision": (["{t}は来週に延期することにしました。","{t}の採用を決定しました。"],
              ["{t}は中止で確定しました。","{t}を優先する方針で合意しました。"]),
 "question": (["{t}はどうなっていますか？","{t}の担当は誰でしょうか？","{t}はいつ終わりますか？"],
              ["{t}、進んでいますか？","{t}を止めているのは何ですか？","{t}の期限は決まっていますか？"]),
 "risk": (["{t}が遅れる恐れがあります。","{t}は期限に間に合わないかもしれません。"],
          ["{t}の遅延で全体が止まる可能性があります。","{t}が審査に落ちる懸念があります。"]),
 "commitment": (["{t}は私が引き受けます。","明日までに{t}をやります。"],
                ["{t}、任せてください。金曜に出します。","{t}は責任を持って終わらせます。"]),
 "watch": (["{t}の推移を見ておいてください。","{t}を注視しておきましょう。"],
           ["{t}の動向を追っておいてください。","公開後、{t}をチェックしておいて。"]),
 "negative": (["{t}の共有ありがとうございます。","{t}の会議、お疲れさまでした。"],
              ["{t}の資料、拝見しました。","{t}の件、承知しました。"]),
}
R2_JA = {  # casual / no-punctuation / embedded variants, new forms
 "action": (["{t}やっといて","{t}の件、対応よろしく","{t}を先に進めておいてください"],
            ["{t}、手が空いたらお願い","{t}の確認、今日中によろしくお願いします","{t}を回しておいて"]),
 "decision": (["{t}は現行案でいくことにした","{t}の見送りを決めた"],
              ["{t}、廃止で決まりました","{t}は来期に回すことで決着しました"]),
 "question": (["{t}ってどうなってる？","{t}の進捗は？","{t}、誰が持ってるんだっけ"],
              ["{t}はもう終わった？","{t}の目処は立ってる？","{t}、いつ出せる？"]),
 "risk": (["{t}、このままだと危ないかも","{t}が詰まると全部遅れる"],
          ["{t}の担当が倒れると回らなくなる","{t}、予算を圧迫しそう"]),
 "commitment": (["{t}は俺がやる","{t}、明日までに出すね"],
                ["{t}は僕が巻き取ります","{t}、今週中に仕上げます"]),
 "watch": (["{t}、様子見で","{t}の数字、毎日見てる"],
           ["{t}はしばらく見守ろう","{t}の反応を追いかけておく"]),
 "negative": (["{t}、了解です","{t}の件ありがとう"],
              ["{t}、確認しました。問題ありません","{t}は大丈夫でした"]),
}
Q_FORMS = {  # question-heavy, other langs (tuning, holdout)
 "en": (["What is blocking {t}?","Who owns {t}?","When will {t} be ready?"],
        ["Has {t} been approved yet?","Is there an update on {t}?","Should we delay {t}?"]),
 "ar": (["متى سيكون {t} جاهزًا؟","من المسؤول عن {t}؟"],
        ["هل تمت الموافقة على {t}؟","ما الذي يعيق {t}؟"]),
 "zh": (["{t}什么时候能准备好？","{t}谁负责？"],
        ["{t}批准了吗？","{t}的进展如何？"]),
 "fr": (["Quand {t} sera-t-il prêt ?","Qui s'occupe de {t} ?"],
        ["{t} a-t-il été approuvé ?","Où en est {t} ?"]),
 "es": (["¿Cuándo estará listo {t}?","¿Quién se encarga de {t}?"],
        ["¿Ya se aprobó {t}?","¿Cómo va {t}?"]),
}
Q_TOPICS = {"en":(["the budget","the launch","the contract","the report"],["the roadmap","the invoice","the hiring plan","the release"]),
 "ar":(["الميزانية","الإطلاق","العقد","التقرير"],["خطة الطريق","الفاتورة","التوظيف","الإصدار"]),
 "zh":(["预算","发布","合同","报告"],["路线图","发票","招聘","版本"]),
 "fr":(["le budget","le lancement","le contrat","le rapport"],["la feuille de route","la facture","le recrutement","la version"]),
 "es":(["el presupuesto","el lanzamiento","el contrato","el informe"],["la hoja de ruta","la factura","la contratación","la versión"])}
THOUGHT = {  # thought-level units JA/EN
 "premise": (["前提として、{t}は期限内に終わる想定です。","Assumption: {t} stays within budget."],
             ["{t}が前提条件を満たすことが出発点です。","We assume {t} has an owner."]),
 "option": (["選択肢として{t}を延期する案があります。","Option: delay {t} by a week."],
            ["{t}を分割する案も考えられます。","Alternative: split {t} into two phases."]),
 "evidence": (["根拠として{t}の数字が改善しています。","Evidence: {t} metrics improved last week."],
              ["{t}の実績が裏付けになっています。","Data shows {t} conversion rose."]),
 "counterargument": (["反論として{t}はコストが増えます。","Counterpoint: {t} raises cost."],
                     ["ただし{t}には反対意見もあります。","However, {t} may hurt quality."]),
 "decision": (["結論として{t}を進めます。","Decision: proceed with {t}."],
              ["{t}の実施を決定しました。","We decided to ship {t}."]),
 "uncertainty": (["{t}の見通しは不確実です。","Uncertainty: {t} timeline is unclear."],
                 ["{t}がどうなるかは未知数です。","It is unknown whether {t} will pass review."]),
}
SUFFIX = [" [owner: Owner{i}; date: 2026-{m:02d}-{d:02d}]"," (owner Owner{i}, 2027-{m:02d}-{d:02d})"," — Owner{i}, 2026-{m:02d}-{d:02d}",""]

R3_Q = {  # approval/status questions vs decisions, embedded JA
 "zh": (["{t}已经批准了吗？","{t}通过了吗？"],["{t}批下来了吗？","{t}定了吗？"]),
 "en": (["Has {t} been signed off?","Did we approve {t}?"],
        ["Was {t} greenlit?","Have we locked in {t}?"]),
 "ja": (["{t}は承認されましたか？","{t}、決まりましたか？"],
        ["{t}は通った？","{t}、確定した？"]),
}
def gen_round(rnd, total):
    rng = random.Random(20261212 + rnd)
    ja = R1_JA if rnd == 1 else R2_JA
    if rnd == 3:
        rows=[]; seen=set(); dup=0
        plan=[]
        for lang,(tf,hf) in R3_Q.items():
            tops = JA_TOPICS if lang=="ja" else Q_TOPICS[lang]
            plan.append((lang,"question",tf,hf,tops,int(total*0.5/3)))
        for kind,(tf,hf) in THOUGHT.items():
            plan.append(("ja/en","thought:"+kind,tf,hf,JA_TOPICS,int(total*0.5/6)))
        for lang,label,tf,hf,topics,n in plan:
            for split,forms,tops,frac in (("tuning",tf,topics[0],0.8),("holdout",hf,topics[1],0.2)):
                want=int(n*frac); made=0; guard=0
                while made<want and guard<want*50:
                    guard+=1
                    text=rng.choice(forms).format(t=rng.choice(tops))
                    text+=rng.choice(SUFFIX).format(i=rng.randrange(500),m=rng.randrange(1,13),d=rng.randrange(1,29))
                    h=hashlib.sha256(text.encode()).digest()
                    if h in seen: dup+=1; continue
                    seen.add(h)
                    rows.append({"text":text,"label":label,"lang":lang,"split":split,
                        "confidence":round(rng.uniform(0.75,0.97),2),
                        "weight":round(rng.uniform(0.5,1.0),3),
                        "source":"template","round":rnd}); made+=1
        rng.shuffle(rows); return rows,dup
    rows = []
    # allocation: JA 50%, questions other langs 25%, thought 25%
    plan = []
    for kind, (tf, hf) in ja.items():
        plan.append(("ja", kind, tf, hf, JA_TOPICS, int(total*0.5/7)))
    for lang, (tf, hf) in Q_FORMS.items():
        plan.append((lang, "question", tf, hf, Q_TOPICS[lang], int(total*0.25/5)))
    for kind, (tf, hf) in THOUGHT.items():
        plan.append(("ja/en", "thought:"+kind, tf, hf, JA_TOPICS, int(total*0.25/6)))
    seen=set(); dup=0
    for lang, label, tf, hf, topics, n in plan:
        for split, forms, tops, frac in (("tuning",tf,topics[0],0.8),("holdout",hf,topics[1],0.2)):
            want=int(n*frac); made=0; guard=0
            while made<want and guard<want*50:
                guard+=1
                text=rng.choice(forms).format(t=rng.choice(tops))
                text+=rng.choice(SUFFIX).format(i=rng.randrange(500),m=rng.randrange(1,13),d=rng.randrange(1,29))
                # context prefix for uniqueness/naturalness
                if rng.random()<0.5:
                    text=rng.choice(["共有です。","FYI: ","速報: ","メモ: ",""])+text
                h=hashlib.sha256(text.encode()).digest()
                if h in seen: dup+=1; continue
                seen.add(h)
                rows.append({"text":text,"label":label,"lang":lang,"split":split,
                             "confidence":round(rng.uniform(0.75,0.97),2),
                             "weight":round(rng.uniform(0.5,1.0),3),
                             "source":"template","round":rnd})
                made+=1
    rng.shuffle(rows)
    return rows, dup

def evaluate(rows, split, cap=30000):
    pool=[r for r in rows if r["split"]==split and not r["label"].startswith("thought:")]
    if len(pool)>cap:  # deterministic stride sample, proportions kept
        step=len(pool)/cap; pool=[pool[int(i*step)] for i in range(cap)]
    rows=pool
    ex=RuleExtractor(); tp=fp=fn=correct=n=0
    per_lang=collections.defaultdict(lambda:[0,0]); per_type=collections.defaultdict(lambda:[0,0])
    misses=collections.Counter()
    for r in rows:
        if r["split"]!=split or r["label"].startswith("thought:"): continue
        gold=KIND.get(r["label"],r["label"]); found=ex.extract(r["text"])
        pred=found[0].kind if found else None
        n+=1; correct+=int(pred==gold)
        if gold and pred==gold: tp+=1
        if pred and pred!=gold: fp+=1
        if gold and pred!=gold: fn+=1
        per_lang[r["lang"]][0]+=int(pred==gold); per_lang[r["lang"]][1]+=1
        per_type[r["label"]][0]+=int(pred==gold); per_type[r["label"]][1]+=1
        if pred!=gold: misses[(r["lang"],r["label"],pred)]+=1
    return {"n":n,"precision":round(tp/(tp+fp),4) if tp+fp else None,
            "recall":round(tp/(tp+fn),4) if tp+fn else None,
            "accuracy":round(correct/n,4) if n else None,
            "accuracy_by_lang":{k:round(v[0]/v[1],4) for k,v in sorted(per_lang.items())},
            "accuracy_by_type":{k:round(v[0]/v[1],4) for k,v in sorted(per_type.items())},
            "top_misses":[{"lang":k[0],"gold":k[1],"pred":k[2],"count":v} for k,v in misses.most_common(12)]}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--round",type=int,required=True)
    ap.add_argument("--lines",type=int,default=600000)
    ap.add_argument("--reeval",action="store_true",help="re-score frozen dataset")
    a=ap.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if a.reeval:
        path=OUT/f"round{a.round}.jsonl.gz"
        rows=[json.loads(l) for l in gzip.open(path,"rt",encoding="utf-8")]
        print(json.dumps({"round":a.round,"lines":len(rows),
          "tuning_eval":evaluate(rows,"tuning"),
          "holdout_eval":evaluate(rows,"holdout")},ensure_ascii=False,indent=1))
        return
    t0=time.time(); rows,dup=gen_round(a.round,a.lines)
    path=OUT/f"round{a.round}.jsonl.gz"
    with gzip.open(path,"wt",encoding="utf-8",compresslevel=6) as fh:
        for r in rows: fh.write(json.dumps(r,ensure_ascii=False)+"\n")
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    hold=[r for r in rows if r["split"]=="holdout"]
    hhash=hashlib.sha256("\n".join(sorted(r["text"] for r in hold)).encode()).hexdigest()
    manifest={"round":a.round,"lines":len(rows),"file":path.name,"bytes":path.stat().st_size,
      "sha256_gz":sha,"holdout_frozen_hash":hhash,"duplicates_rejected":dup,
      "seconds":round(time.time()-t0,2),"api_spend_usd":0,
      "by_lang":dict(collections.Counter(r["lang"] for r in rows)),
      "by_label":dict(collections.Counter(r["label"] for r in rows)),
      "by_split":dict(collections.Counter(r["split"] for r in rows)),
      "tuning_eval":evaluate(rows,"tuning"),"holdout_eval":evaluate(rows,"holdout"),
      "storage":"private local only; aggregates published"}
    (OUT/f"round{a.round}-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=1)+"\n")
    print(json.dumps(manifest,ensure_ascii=False,indent=1))

if __name__=="__main__": main()
