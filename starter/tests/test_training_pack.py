import gzip, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
import build_dataset, eval_holdout

class TrainingPack(unittest.TestCase):
    def fixture(self, d):
        rows=[]
        for lang in build_dataset.LANGS:
            for lab in build_dataset.EXTRACTION:
                for split in ("tuning","holdout"):
                    for i in range(3):
                        rows.append({"text":f"{lang} {lab} {split} {i}","label":lab,
                                     "lang":lang,"split":split,"source":"template"})
            for lab in build_dataset.THOUGHT:
                for split in ("tuning","holdout"):
                    rows.append({"text":f"{lang} thought {lab} {split}",
                                 "label":f"thought:{lab}","lang":lang,
                                 "split":split,"source":"template"})
        p=Path(d)/"src.jsonl.gz"
        with gzip.open(p,"wt",encoding="utf-8") as f:
            for r in rows: f.write(json.dumps(r)+"\n")
        corr=Path(d)/"corr.json"
        corr.write_text(json.dumps([{"detail":"fix x","categories":["missing-fields"]}]))
        return p, corr

    def test_build_balanced_weighted_frozen(self):
        with tempfile.TemporaryDirectory() as d:
            src,corr=self.fixture(d)
            m=build_dataset.build([src], Path(d)/"pack", 2, 1, corr)
            self.assertEqual(m["train_holdout_text_overlap"],0)
            self.assertEqual(m["human_correction_examples"],1)
            train=[json.loads(l) for l in open(Path(d)/"pack/train.jsonl")]
            human=[r for r in train if r["source"]=="human-correction"]
            self.assertEqual(len(human),10)  # 10x weight
            self.assertTrue(all(r["sample_weight"]==10.0 for r in human))
            self.assertEqual(set(m["train"]["by_task"]),
                             {"extraction","thought-type","premise-judge","correction"})
            self.assertEqual(len(m["holdout_frozen_hash"]),64)
            hold=[json.loads(l) for l in open(Path(d)/"pack/holdout.jsonl")]
            self.assertFalse(any(r["source"]=="human-correction" for r in hold))

    def test_eval_scores_and_bypass(self):
        hold=[{"task":"premise-judge","messages":[
                {"role":"system","content":"s"},{"role":"user","content":"u"},
                {"role":"assistant","content":json.dumps({"verdict":v})}]}
              for v in ("violation","violation","compliant")]
        s=eval_holdout.score(hold,["compliant","violation","compliant"])
        self.assertEqual(s["premise-judge"]["premise_bypass_rate"],0.5)
        self.assertAlmostEqual(s["premise-judge"]["accuracy"],2/3,places=3)

if __name__=="__main__":
    unittest.main()
