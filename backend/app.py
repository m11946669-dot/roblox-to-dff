
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import Response

app = FastAPI(title="Roblox to DFF Converter", version="0.2.0")

@app.get("/")
def home():
    return {"message": "Roblox to DFF Converter API"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/tools")
def check_tools():
    return {
        "rbx_util": shutil.which("rbx-util"),
        "status": "ready"
    }

@app.post("/convert")
async def convert(file: UploadFile = File(...)):
    if not shutil.which("rbx-util"):
        raise HTTPException(500, "rbx-util not installed")

    suffix = Path(file.filename or "").suffix.lower()

    formats = {
        ".rbxm": ".rbxmx",
        ".rbxl": ".rbxlx"
    }

    if suffix not in formats:
        raise HTTPException(400, "รองรับเฉพาะ .rbxm และ .rbxl")

    data = await file.read()

    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "ไฟล์ว่างหรือมีขนาดเกิน 50 MB")

    try:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / f"input{suffix}"
            output = Path(folder) / f"output{formats[suffix]}"

            source.write_bytes(data)

            result = subprocess.run(
                [
                    "rbx-util",
                    "convert",
                    str(source),
                    str(output)
                ],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0 or not output.exists():
                raise HTTPException(
                    422,
                    "อ่านไฟล์ Roblox ไม่สำเร็จ: " + result.stderr[-1000:]
                )

            converted = output.read_bytes()

        return Response(
            content=converted,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition":
                f'attachment; filename="converted{formats[suffix]}"'
            }
        )

    except subprocess.TimeoutExpired:
        raise HTTPException(408, "ใช้เวลาแปลงนานเกินไป")
