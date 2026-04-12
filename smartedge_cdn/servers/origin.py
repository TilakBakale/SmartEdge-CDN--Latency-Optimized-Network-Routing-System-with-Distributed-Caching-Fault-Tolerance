from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse


ORIGIN_STORAGE = Path(os.getenv("ORIGIN_STORAGE", "origin_storage")).resolve()

app = FastAPI(title="SmartEdge Origin", version="1.0.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "role": "origin"}


@app.get("/get/{filename:path}")
async def get_file(filename: str):
    # Prevent path traversal by resolving within ORIGIN_STORAGE
    candidate = (ORIGIN_STORAGE / filename).resolve()
    if ORIGIN_STORAGE not in candidate.parents and candidate != ORIGIN_STORAGE:
        raise HTTPException(status_code=400, detail="Invalid filename")

    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=str(candidate),
        filename=candidate.name,
        media_type="application/octet-stream",
    )

