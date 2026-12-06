import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from pptx import Presentation
from reportlab.pdfgen import canvas

from backend.ai import Provider, Settings, grounded_answer, Answer, REFUSAL
from backend.documents import chunk, text_units
from backend.demo import demo_kit
from backend.store import pack
from backend.main import app

SOURCE=Path("sample/attention.txt").read_text()
HEADERS={"X-Revision-Client":"1"}

class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env=patch.dict(os.environ,{"AI_MODE":"demo","DB_PATH":str(Path(self.temp.name)/"kit.db"),"ACCESS_CODE":"","COOKIE_SECURE":"false"})
        self.env.start();self.addCleanup(self.env.stop)
        self.client=TestClient(app)
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
        self.client.get("/api/session").raise_for_status()

    def lecture(self,source=SOURCE):
        r=self.client.post("/api/lectures",data={"text":source},headers=HEADERS)
        self.assertEqual(r.status_code,201,r.text)
        return r.json()

    def kit(self,id,count=5):
        r=self.client.post(f"/api/lectures/{id}/generate",json={"count":count},headers=HEADERS)
        self.assertEqual(r.status_code,201,r.text)
        return r.json()

    def ask(self,lecture,text):
        r=self.client.post(f"/api/lectures/{lecture}/ask",json={"question":text},headers=HEADERS)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_all_summary_versions_and_mcq_counts(self):
        source=self.lecture()
        for n in (5,10,15,20):
            data=self.kit(source["id"],n)["kit"]
            self.assertEqual(len(data["quiz"]),n)
            self.assertEqual(len({q["question"] for q in data["quiz"]}),n)
            self.assertTrue(all(len(set(q["options"]))==4 and "correct" not in q for q in data["quiz"]))
            self.assertNotEqual(data["quick"],data["standard"][:len(data["quick"])])
            self.assertNotEqual(data["detailed"],data["standard"])
            self.assertSetEqual({q["tier"] for q in data["exam"]},{2,5,10})
            self.assertTrue(all("answer" not in q for q in data["exam"]))
            self.assertIn("self-attention"," ".join(c["topic"] for c in data["concepts"]).lower())

    def test_quiz_feedback_weak_topics_and_saved_attempt(self):
        kit=self.kit(self.lecture()["id"])
        base=f"/api/kits/{kit['id']}"
        self.assertIsNone(self.client.get(base+"/attempt").json())
        keys=[]
        for i in range(5):
            f=self.client.post(base+"/check",json={"question":i,"option":0},headers=HEADERS).json()
            keys.append(f["correct"])
        keys[-1]=(keys[-1]+1)%4
        r=self.client.post(base+"/submit",json={"answers":keys},headers=HEADERS).json()
        self.assertEqual((r["score"],r["incorrect"],r["percent"]),(4,1,80))
        self.assertEqual(len(r["weak"]),1)
        self.assertEqual(self.client.get(base+"/attempt").json(),r)
        self.assertTrue(self.client.get(base+"/exam/0").json()["answer"])

    def test_rag_source_quotes_and_refusal(self):
        l=self.lecture()
        result=self.ask(l["id"],"What is the difference between soft and hard attention?")
        self.assertIn("weighted combination",result["answer"])
        self.assertIn("discrete source position",result["answer"])
        self.assertGreaterEqual(len(result["sources"]),2)
        self.assertTrue(all(s["quote"] in SOURCE for s in result["sources"]))
        self.assertEqual(self.ask(l["id"],"What is the capital of France?"),{"answer":REFUSAL,"sources":[]})

    def test_pdf_export_and_ownership(self):
        l=self.lecture();k=self.kit(l["id"])
        url=f"/api/kits/{k['id']}"
        res=self.client.get(url+"/pdf")
        self.assertEqual(res.status_code,200)
        pdf=PdfReader(io.BytesIO(res.content))
        s=" ".join(x.extract_text() for x in pdf.pages)
        self.assertIn("Attention in Neural Networks",s)
        self.assertIn("Exam practice and model answers",s)
        self.assertIn("Last-minute revision sheet",s)
        with TestClient(app) as other:
            other.get("/api/session")
            self.assertEqual(other.get(url+"/pdf").status_code,404)
            self.assertEqual(other.post(f"/api/lectures/{l['id']}/ask",json={"question":"test question"},headers=HEADERS).status_code,404)
        r=self.client.request("DELETE",f"/api/lectures/{l['id']}",headers={**HEADERS,"content-length":"0"})
        self.assertEqual(r.status_code,204)
        self.assertEqual(self.client.get(url).status_code,404)

    def test_input_formats_and_end_of_lecture(self):
        first="Soft attention takes a weighted combination of values from multiple source positions."
        last="The ZELDA shelf is the chosen destination for the final observation."
        pdf=io.BytesIO();c=canvas.Canvas(pdf);c.drawString(60,740,first);c.showPage();c.drawString(60,740,last);c.save()
        doc=Document();doc.add_heading("Soft attention",1);doc.add_paragraph(first);doc.add_heading("Final observation",1);doc.add_paragraph(last)
        docbytes=io.BytesIO();doc.save(docbytes)
        pres=Presentation()
        for s in [first,last]:
            slide=pres.slides.add_slide(pres.slide_layouts[5]);slide.shapes.title.text=s
        pptbytes=io.BytesIO();pres.save(pptbytes)
        for name,data,label in [("notes.txt",(first+"\n\n"+last).encode(),"Text section 2"),("notes.pdf",pdf.getvalue(),"Page 2"),
                                 ("notes.docx",docbytes.getvalue(),"Final observation"),("notes.pptx",pptbytes.getvalue(),"Slide 2")]:
            with self.subTest(name=name):
                r=self.client.post("/api/lectures",files={"file":(name,data)},headers=HEADERS)
                self.assertEqual(r.status_code,201,r.text)
                answer=self.ask(r.json()["id"],"What is the ZELDA shelf chosen for?")
                self.assertIn(last,answer["answer"])
                self.assertTrue(any(s["label"]==label for s in answer["sources"]))

    def test_configured_api_round_trip_with_provider_stub(self):
        made=self.lecture()
        chunks,_=chunk(text_units(SOURCE))
        demo=Provider()
        expected=demo_kit(chunks,Settings(count=5))
        evidence="Hard attention selects a discrete source position instead of averaging all positions."
        source=next(c["id"] for c in chunks if evidence in c["text"])
        calls=[]
        def fake_request(route,payload):
            calls.append(route)
            if route=="embeddings":
                vectors=demo.embed(payload["input"])
                return {"data":[{"index":i,"embedding":row.tolist()} for i,row in enumerate(vectors)]}
            if "each evidence quote" in payload["messages"][-1]["content"].lower():
                result={"supported":True,"answer":evidence,"evidence":[{"source":source,"quote":evidence}]}
            else:
                result=expected
            return {"choices":[{"message":{"content":pack(result)}}]}
        with patch.dict(os.environ,{"AI_MODE":"api","AI_API_KEY":"stub-not-a-real-key","AI_MIN_SIMILARITY":"0.04"}),patch.object(Provider,"request",side_effect=fake_request):
            self.assertEqual(self.kit(made["id"])["mode"],"api")
            reply=self.ask(made["id"],"What is hard attention?")
            self.assertEqual(reply["sources"][0]["quote"],evidence)
            self.assertEqual(calls,["chat/completions","embeddings","embeddings","chat/completions"])
            self.ask(made["id"],"What is hard attention?")
            self.assertEqual(calls[-2:],["embeddings","chat/completions"])

    def test_validation_access_and_api_refusal(self):
        for name,content in [("empty.txt",b""),("bad.jpg",b"not notes"),("bad.docx",b"broken")]:
            res=self.client.post("/api/lectures",files={"file":(name,content)},headers=HEADERS)
            self.assertEqual(res.status_code,422)
        self.assertEqual(self.client.post("/api/lectures",data={"text":SOURCE}).status_code,403)
        with patch.dict(os.environ,{"ACCESS_CODE":"example-test-code"}):
            self.assertEqual(self.client.post("/api/lectures",data={"text":SOURCE},headers=HEADERS).status_code,401)
        provider=Provider()
        chunks=[{"id":1,"label":"Text","text":"Next, the ZELDA shelf is the chosen destination."}]
        matrix=provider.embed([chunks[0]["text"]])
        vec=provider.embed(["ZELDA shelf"])
        provider.mode="api"
        with patch.object(provider,"embed",return_value=vec),patch.object(provider,"complete",return_value=Answer(supported=True,answer="False answer.",evidence=[{"source":1,"quote":"This excerpt does not exist."}])):
            self.assertEqual(grounded_answer(provider,chunks,matrix,"ZELDA shelf"),{"answer":REFUSAL,"sources":[]})

if __name__=="__main__": unittest.main()
