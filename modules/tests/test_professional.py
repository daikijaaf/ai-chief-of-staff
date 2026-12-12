import os, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import professional as P

class TestProfessional(unittest.TestCase):
    def setUp(self): self.d=tempfile.mkdtemp()
    def test_stats(self):
        d=P.describe([1,2,3,4]); self.assertEqual(d["n"],4); self.assertEqual(d["median"],2.5)
        self.assertAlmostEqual(P.correlation([1,2,3],[2,4,6]),1.0)
        r=P.linear_regression([1,2,3],[3,5,7]); self.assertAlmostEqual(r["slope"],2.0)
        c=P.describe_csv("a,b\n1,x\n2,y\n, x\n"); self.assertEqual(c["rows"],3)
        self.assertEqual(c["columns"]["a"]["missing"],1)
    def test_finance(self):
        self.assertAlmostEqual(P.npv(0.1,[-100,110]),0.0,places=6)
        self.assertAlmostEqual(P.irr([-100,110]),0.1,places=4)
        f=P.pipeline_forecast([{"amount":100,"probability":0.5},{"amount":50,"probability":1}])
        self.assertEqual(f["weighted"],100)
        self.assertEqual(P.risk_score(5,3)["band"],"high")
    def test_schedule_and_scan(self):
        ev=[{"title":"a","start":"2026-01-01T09:00","end":"2026-01-01T10:00"},
            {"title":"b","start":"2026-01-01T09:30","end":"2026-01-01T10:30"},
            {"title":"c","start":"2026-01-01T11:00","end":"2026-01-01T12:00"}]
        self.assertEqual(P.schedule_conflicts(ev),[("a","b")])
        src="api_key = 'abcdefgh12345678'\n# TODO fix\nprint('x')\n"
        kinds=[k for _,k in P.code_review_scan(src)]
        self.assertIn("possible secret literal",kinds); self.assertIn("TODO/FIXME",kinds)
        self.assertGreater(P.readability("Short sentence. Another one here.")["words"],0)
    def test_docx_pptx_xlsx(self):
        docx=os.path.join(self.d,"t.docx")
        P.write_docx(docx,"Title",["# Head","Body text."])
        with zipfile.ZipFile(docx) as z:
            self.assertIn("word/document.xml",z.namelist())
            self.assertIn(b"Body text",z.read("word/document.xml"))
        pptx=os.path.join(self.d,"t.pptx")
        P.write_pptx(pptx,[("Claim",["evidence one","evidence two"]),("Next",["step"])])
        with zipfile.ZipFile(pptx) as z:
            self.assertIn("ppt/slides/slide2.xml",z.namelist())
        xlsx=os.path.join(self.d,"t.xlsx")
        res=P.write_xlsx(xlsx,[["item","amount"],["a",10],["b",20],["total","=SUM(B2:B3)"]])
        self.assertIn(res["engine"],("openpyxl","stdlib-ooxml"))
        with zipfile.ZipFile(xlsx) as z: self.assertTrue(z.namelist())
        lp=P.libreoffice_pass(xlsx,outdir=self.d)
        self.assertIn(lp["status"],("converted","unavailable","failed"))
    def test_skills_registry(self):
        root=os.path.join(os.path.dirname(__file__),"..","..","skills")
        index=open(os.path.join(root,"README.md")).read()
        self.assertIn("completeness is not claimed",index)
        for slug in ("excel-workbooks","sales-crm-pipeline","negotiation",
                     "health-support","causality-counterfactuals",
                     "corrigibility-alignment","disaster-resilience-backup"):
            text=open(os.path.join(root,slug,"SKILL.md")).read()
            for section in ("## Workflow","## Quality gates","## Metrics",
                            "## Standing stops","## Implementation status"):
                self.assertIn(section,text,slug)
if __name__=="__main__": unittest.main()
