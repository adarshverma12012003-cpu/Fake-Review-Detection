#!/usr/bin/env python3
"""Lightweight FastAPI model server to provide fill-mask and paraphrase endpoints.
Run with: python review/model_server.py
"""
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional

ROOT_PATH = Path(__file__).resolve().parents[1]
if str(ROOT_PATH) not in sys.path:
    sys.path.insert(0, str(ROOT_PATH))

from review.transformers_utils import get_pipeline

app = FastAPI(title="Model Server")

class FillMaskRequest(BaseModel):
    text: str
    top_k: Optional[int] = 1

 
class ParaphraseRequest(BaseModel):
    text: str
    max_length: Optional[int] = 128

@app.get('/health')
def health():
    return {"status": "ok"}

@app.post('/fill-mask')
def fill_mask(req: FillMaskRequest):
    filler = get_pipeline('fill-mask', 'bert-base-uncased', top_k=req.top_k)
    if filler is None:
        raise HTTPException(status_code=503, detail="Fill-mask pipeline unavailable")
    try:
        out = filler(req.text)
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post('/paraphrase')
def paraphrase(req: ParaphraseRequest):
    paraphraser = get_pipeline('text2text-generation', 't5-small', tokenizer_name='t5-small')
    if paraphraser is None:
        raise HTTPException(status_code=503, detail="Paraphrase pipeline unavailable")
    try:
        out = paraphraser(req.text, max_length=req.max_length, num_return_sequences=1)
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == '__main__':
    try:
        from importlib import import_module
        uvicorn = import_module('uvicorn')
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "uvicorn is required to run this server. Install it with 'pip install uvicorn'."
        ) from exc

    uvicorn.run(app, host='127.0.0.1', port=9000)
