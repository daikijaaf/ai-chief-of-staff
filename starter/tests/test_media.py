import json, tempfile, unittest
from pathlib import Path
from chief import media
class MediaTest(unittest.TestCase):
    def test_ingest_dedupe_label_aggregates(self):
        with tempfile.TemporaryDirectory() as d:
            store=str(Path(d)/"m.jsonl")
            items=[{"source":"x","url":"https://example.invalid/1","text":"決定しました"},
                   {"source":"tiktok","url":"https://example.invalid/2","text":"これは何ですか？"},
                   {"source":"yahoo-news","url":"https://example.invalid/3","text":"速報"}]
            self.assertEqual(media.ingest(store,items),{"added":3,"skipped":0})
            self.assertEqual(media.ingest(store,items),{"added":0,"skipped":3})
            agg=media.aggregates(store)
            self.assertEqual(agg["total"],3)
            self.assertEqual(agg["by_kind"].get("decision"),1)
            self.assertEqual(agg["by_kind"].get("question"),1)
    def test_unknown_source_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                media.ingest(str(Path(d)/"m.jsonl"),[{"source":"nope","text":"x"}])
if __name__=="__main__": unittest.main()
