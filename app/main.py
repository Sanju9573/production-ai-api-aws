"""Production AI API: chat, document upload, history, health and metrics endpoints."""
import json
import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import llm
from app.db import Base, Document, Message, engine, get_db
from app.metrics import metrics

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("api")

MAX_UPLOAD_BYTES = 1_000_000


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Production AI API", lifespan=lifespan)


@app.middleware("http")
async def observe(request: Request, call_next):
    start, status = time.perf_counter(), 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        ms = (time.perf_counter() - start) * 1000
        if request.url.path != "/metrics":
            metrics.record(ms, status)
        log.info(json.dumps({"method": request.method, "path": request.url.path,
                             "status": status, "latency_ms": round(ms, 1)}))


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)


@app.post("/chat")
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    db.add(Message(session_id=req.session_id, role="user", content=req.message))
    db.commit()
    rows = db.scalars(select(Message).where(Message.session_id == req.session_id)
                      .order_by(Message.id.desc()).limit(10)).all()
    history = [{"role": m.role, "content": m.content} for m in reversed(rows)]
    snippets = [f"{d.filename}: {d.content[:1500]}" for d in
                db.scalars(select(Document).order_by(Document.id.desc()).limit(3))]
    try:
        reply = llm.generate(history, snippets)
    except Exception as exc:
        log.exception("llm call failed")
        raise HTTPException(status_code=502, detail="LLM backend unavailable") from exc
    db.add(Message(session_id=req.session_id, role="assistant", content=reply))
    db.commit()
    return {"session_id": req.session_id, "reply": reply}


@app.post("/documents", status_code=201)
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="file too large (max 1 MB)")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="only UTF-8 text files are supported") from None
    doc = Document(filename=file.filename or "untitled.txt", content=content)
    db.add(doc)
    db.commit()
    return {"id": doc.id, "filename": doc.filename, "characters": len(content)}


@app.get("/history")
def history(session_id: str, limit: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(Message).where(Message.session_id == session_id)
                      .order_by(Message.id).limit(min(limit, 200))).all()
    return {"session_id": session_id,
            "messages": [{"role": m.role, "content": m.content} for m in rows]}


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ok"}


@app.get("/metrics")
def get_metrics():
    return metrics.snapshot()
