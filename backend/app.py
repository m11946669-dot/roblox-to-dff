import shutil
import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Roblox to DFF Converter",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_SIZE = 100 * 1024 * 1024
SUPPORTED = {".rbxm", ".rbxl", ".rbxmx", ".rbxlx"}


@app.get("/")
def home():
    return {
        "name": "Roblox to DFF",
        "status": "online",
        "version": "0.1.0"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/convert")
async def convert(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()

    if ext not in SUPPORTED:
        raise HTTPException(
            status_code=400,
            detail="รองรับ RBXM และ RBXL เท่านั้น"
        )

    data = await file.read(MAX_SIZE + 1)

    if len(data) > MAX_SIZE:
        raise HTTPException(
            status_code=413,
            detail="ไฟล์มีขนาดใหญ่เกิน 100 MB"
        )

    if not data:
        raise HTTPException(
            status_code=400,
            detail="ไฟล์ว่าง"
        )

    # Conversion engine will be connected here.
    raise HTTPException(
        status_code=501,
        detail="ระบบแปลงโมเดลยังอยู่ระหว่างพัฒนา"
    )
@app.get("/tools")
def check_tools():
    return {
        "rbx_util": shutil.which("rbx-util"),
        "status": "checking"
    }
