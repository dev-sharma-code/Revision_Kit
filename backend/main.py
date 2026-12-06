import hmac
import logging
import os
import re
import secrets
import threading
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import numpy as np
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.requests import Request

from .ai import Provider, ProviderError, Settings, grounded_answer, model_kit, vector_backend
from .demo import demo_kit
from .documents import MAX_BYTES, MAX_TEXT, chunk, extract, text_units
from .export import export_pdf
from .store import db, init, pack, unpack

ROOT = Path(__file__).resolve().parent.parent
CLIENT = ROOT / "frontend"
TOKEN = re.compile(r"[a-f0-9]{64}")
LOCK = threading.BoundedSemaphore(2)
COOKIE = "revision_session"

@asynccontextmanager
async def lifespan(app):
    init()
    yield
app = FastAPI(title="Lecture-to-Revision Kit",version="1.0",lifespan=lifespan,
              docs_url=None,redoc_url=None,openapi_url=None)

@app.middleware("http")
async def boundaries(request, call_next):
    if request.url.path.startswith("/api") and request.method in {"POST","DELETE"}:
        limit = MAX_BYTES+64*1024 if request.url.path=="/api/lectures" else 24*1024
        raw_length = request.headers.get("content-length")
        if raw_length is None:
            return JSONResponse({"detail":"Content-Length is required."},411)
        try:
            if not 0 <= int(raw_length) <= limit:
                return JSONResponse({"detail":"Input is too large. The upload limit is 12 MB."},413)
        except ValueError:
            return JSONResponse({"detail":"Invalid request size."},400)
        if request.headers.get("x-revision-client") != "1":
            return JSONResponse({"detail":"Use the study app to submit this request."},403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Content-Security-Policy"]="default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; style-src 'self'; img-src 'self' data:; script-src 'self'; connect-src 'self'"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"]="no-store"
    response.headers["Permissions-Policy"]="camera=(),microphone=(),geolocation=()"
    return response

@app.exception_handler(ProviderError)
async def provider_failure(_,exc):
    return JSONResponse({"detail":str(exc)},502)

def authorized(code):
    secret=os.getenv("ACCESS_CODE","")
    if not secret:
        return
    if not hmac.compare_digest((code or "").encode(),secret.encode()):
        raise HTTPException(401,"Enter the deployment access code to continue.")

def owner(request):
    token = request.cookies.get(COOKIE,"")
    if not TOKEN.fullmatch(token):
        raise HTTPException(401,"Refresh the page to start a private study session.")
    return token

@app.get("/health")
def health():
    return {"status":"ok"}

@app.get("/api/session")
def session(request:Request):
    response = JSONResponse({"mode":os.getenv("AI_MODE","demo"),"vector_backend":vector_backend(),
                             "locked":bool(os.getenv("ACCESS_CODE")), "max_mb":12})
    if not TOKEN.fullmatch(request.cookies.get(COOKIE,"")):
        response.set_cookie(COOKIE,secrets.token_hex(32),httponly=True,samesite="lax",
                            secure=os.getenv("COOKIE_SECURE","false").lower()=="true",max_age=60*60*24*60)
    return response

def lecture_row(request,id):
    with db() as con:
        row = con.execute("SELECT * FROM lectures WHERE id=? AND owner=?",(id,owner(request))).fetchone()
    if not row: raise HTTPException(404,"Lecture not found in this browser session.")
    return row

def kit_row(request,id):
    with db() as con:
        row=con.execute("SELECT k.*, l.title,l.chunks FROM kits k JOIN lectures l ON l.id=k.lecture WHERE k.id=? AND l.owner=?",(id,owner(request))).fetchone()
    if not row: raise HTTPException(404,"Revision kit not found in this browser session.")
    return row

@app.get("/api/history")
def history(request:Request):
    with db() as con:
        rows=con.execute("""SELECT l.id,title,characters, mode,k.id as kit_id, l.created FROM lectures l
            LEFT JOIN kits k ON k.rowid=(SELECT max(rowid) FROM kits WHERE lecture=l.id)
            WHERE owner=? ORDER BY l.rowid DESC LIMIT 12""",(owner(request),)).fetchall()
    return [dict(r) for r in rows]

def new_lecture(request,title,rows,warnings):
    chunks,total=chunk(rows)
    ident=secrets.token_hex(16)
    title=title.strip().replace("\x00","")[:120] or "Untitled lecture"
    with db() as con:
        if con.execute("SELECT count(*) FROM lectures WHERE owner=?",(owner(request),)).fetchone()[0]>=20:
            raise HTTPException(409,"Delete an older lecture before adding another. This workspace holds 20 lectures.")
        con.execute("INSERT INTO lectures(id,owner,title,chunks,characters,warnings) VALUES (?,?,?,?,?,?)",
            (ident,owner(request),title,pack(chunks),total,pack(warnings)))
    return {"id":ident,"title":title,"characters":total,"chunks":len(chunks),"warnings":warnings}

@app.post("/api/lectures",status_code=201)
def upload(request:Request, file:Annotated[UploadFile|None,File()]=None, text:Annotated[str,Form(max_length=MAX_TEXT)]= "",
           title:Annotated[str,Form(max_length=120)]="", x_access_code:Annotated[str|None,Header()]=None):
    authorized(x_access_code)
    owner(request)
    if bool(file)==bool(text.strip()):
        raise HTTPException(400,"Upload one document or paste text, not both.")
    try:
        if file:
            name=Path(file.filename or "").name
            rows,warnings=extract(name,file.file.read(MAX_BYTES+1))
            return new_lecture(request,title or Path(name).stem,rows,warnings)
        return new_lecture(request,title or text.strip().splitlines()[0][:85],text_units(text),[])
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422,str(exc) if not isinstance(exc,UnicodeError) else "Save TXT files as UTF-8 and try again.") from exc
    except HTTPException:
        raise
    except Exception as exc:
        logging.getLogger(__name__).warning("Document extraction failed (%s)",type(exc).__name__)
        raise HTTPException(422,"Could not read the document. Check its file type or try saving a new copy.") from exc

def lecture_info(row):
    return {"id":row["id"],"title":row["title"],"characters":row["characters"],"chunks":len(unpack(row["chunks"])),"warnings":unpack(row["warnings"])}

@app.get("/api/lectures/{id}")
def lecture(request:Request,id:str):
    return lecture_info(lecture_row(request,id))

@app.delete("/api/lectures/{id}",status_code=204)
def remove(request:Request,id:str,x_access_code:Annotated[str|None,Header()]=None):
    authorized(x_access_code);lecture_row(request,id)
    with db() as con:
        con.execute("DELETE FROM lectures WHERE id=? AND owner=?",(id,owner(request)))
    return Response(status_code=204)

def view_kit(row):
    kit=unpack(row["data"])
    kit["quiz"]=[{"id":i,"question":q["question"],"options":q["options"],"topic":q["topic"]} for i,q in enumerate(kit["quiz"])]
    kit["exam"]=[{"id":i,"tier":q["tier"],"question":q["question"],"source":q["source"]} for i,q in enumerate(kit["exam"])]
    sources={str(c["id"]):c["label"] for c in unpack(row["chunks"])}
    return {"id":row["id"],"lecture":row["lecture"],"title":row["title"],"kit":kit,
            "settings":unpack(row["settings"]),"mode":row["mode"],"sources":sources}

@app.get("/api/kits/{id}")
def read_kit(request:Request,id:str):
    return view_kit(kit_row(request,id))

@app.post("/api/lectures/{id}/generate",status_code=201)
def generate(request:Request,id:str,settings:Settings,x_access_code:Annotated[str|None,Header()]=None):
    authorized(x_access_code)
    row=lecture_row(request,id)
    provider=Provider()
    with db() as con:
        cached=con.execute("SELECT id FROM kits WHERE lecture=? AND settings=? AND mode=? ORDER BY rowid DESC LIMIT 1",
                           (id,pack(settings.model_dump()),provider.mode)).fetchone()
    if cached:
        return read_kit(request,cached["id"])
    if not LOCK.acquire(blocking=False): raise HTTPException(429,"The generator is busy. Try again shortly.")
    try:
        chunks=unpack(row["chunks"])
        kit=demo_kit(chunks,settings) if provider.mode=="demo" else model_kit(provider,chunks,settings)
        kit_id=secrets.token_hex(16)
        with db() as con:
            con.execute("INSERT INTO kits(id,lecture,data,settings,mode) VALUES (?,?,?,?,?)",
                        (kit_id,id,pack(kit),pack(settings.model_dump()),provider.mode))
        return read_kit(request,kit_id)
    finally:
        LOCK.release()

class Pick(BaseModel):
    question: int=Field(ge=0,le=19)
    option: int=Field(ge=0,le=3)
class Submission(BaseModel):
    answers: list[int]=Field(max_length=20,min_length=5)
class Ask(BaseModel):
    question: str=Field(min_length=3,max_length=800)

def feedback(q,i,choice):
    return {"id":i,"selected":choice,"correct":q["correct"],"ok":choice==q["correct"],"explanation":q["explanation"],"topic":q["topic"],"source":q["source"]}

@app.post("/api/kits/{id}/check")
def check(request:Request,id:str,pick:Pick):
    quiz=unpack(kit_row(request,id)["data"])["quiz"]
    if pick.question>=len(quiz): raise HTTPException(422,"Invalid quiz question.")
    return feedback(quiz[pick.question],pick.question,pick.option)

@app.post("/api/kits/{id}/submit")
def submit(request:Request,id:str,submission:Submission):
    quiz=unpack(kit_row(request,id)["data"])["quiz"]
    if len(submission.answers)!=len(quiz) or any(not 0<=a<=3 for a in submission.answers):
        raise HTTPException(422,"Answer every question before submitting.")
    reviews=[feedback(q,i,a) for i,(q,a) in enumerate(zip(quiz,submission.answers))]
    by=defaultdict(lambda:[0,0])
    for f in reviews:
        by[f["topic"]][0]+=int(f["ok"]);by[f["topic"]][1]+=1
    topics=[{"topic":topic,"correct":x,"total":n} for topic,(x,n) in by.items()]
    score=sum(int(f["ok"]) for f in reviews)
    weak=[t for t in topics if t["correct"]<t["total"]]
    result={"score":score,"total":len(quiz),"incorrect":len(quiz)-score,"percent":round(100*score/len(quiz)),
            "strong":[t for t in topics if t["correct"]==t["total"]],"weak":weak,"review":reviews,
            "recommendation":"Revisit "+", ".join(t["topic"] for t in weak[:3])+", then retry the quiz." if weak else "Try the 10-mark questions without looking at the model answers."}
    with db() as con:
        con.execute("INSERT INTO attempts(kit,result) VALUES (?,?)",(id,pack(result)))
    return result

@app.get("/api/kits/{id}/attempt")
def attempt(request:Request,id:str):
    kit_row(request,id)
    with db() as con:
        row=con.execute("SELECT result FROM attempts WHERE kit=? ORDER BY id DESC LIMIT 1",(id,)).fetchone()
    return unpack(row["result"]) if row else None

@app.get("/api/kits/{id}/exam/{number}")
def exam_answer(request:Request,id:str,number:int):
    rows=unpack(kit_row(request,id)["data"])["exam"]
    if not 0<=number<len(rows): raise HTTPException(404,"Question not found.")
    return {"answer":rows[number]["answer"]}

@app.post("/api/lectures/{id}/ask")
def ask(request:Request,id:str,ask:Ask,x_access_code:Annotated[str|None,Header()]=None):
    authorized(x_access_code)
    row=lecture_row(request,id)
    q=ask.question.strip()
    if len(q)<3: raise HTTPException(422,"Enter a lecture question.")
    provider=Provider()
    if not LOCK.acquire(blocking=False): raise HTTPException(429,"The lecture assistant is busy. Try again shortly.")
    try:
        chunks=unpack(row["chunks"])
        if row["embedding_model"]==provider.signature and row["vectors"] is not None:
            vectors=np.frombuffer(row["vectors"],dtype=np.float32).reshape(len(chunks),-1)
        else:
            vectors=provider.embed([c["text"] for c in chunks])
            with db() as con:
                con.execute("UPDATE lectures SET embedding_model=?,vectors=? WHERE id=?",(provider.signature,vectors.tobytes(),id))
        return grounded_answer(provider,chunks,vectors,q)
    finally:
        LOCK.release()

@app.get("/api/kits/{id}/pdf")
def pdf(request:Request,id:str):
    row=kit_row(request,id)
    data=export_pdf(row["title"],unpack(row["data"]),unpack(row["settings"]),row["mode"])
    return Response(data,media_type="application/pdf",headers={"Content-Disposition":'attachment; filename="Revision-Kit.pdf"'})

@app.get("/sample")
def sample():
    return FileResponse(ROOT/"sample"/"attention.txt",media_type="text/plain")

@app.get("/")
def home():
    return FileResponse(CLIENT/"index.html")
app.mount("/assets",StaticFiles(directory=CLIENT/"src"),name="assets")
