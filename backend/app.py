import xml.etree.ElementTree as ET
import xml.etree.ElementTree as ET
from fastapi import UploadFile, File, HTTPException

@app.post("/inspect")
async def inspect_model(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".rbxmx"):
        raise HTTPException(400, "กรุณาเลือกไฟล์ .rbxmx")

    data = await file.read()

    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "ไฟล์ว่างหรือมีขนาดเกิน 50 MB")

    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise HTTPException(400, "ไฟล์ XML ไม่ถูกต้อง")

    parts = []

    for item in root.iter("Item"):
        props = item.find("Properties")
        if props is None:
            continue

        values = {
            p.attrib.get("name"): p.text or ""
            for p in props
        }

        parts.append({
            "class": item.attrib.get("class"),
            "name": values.get("Name", ""),
            "referent": item.attrib.get("referent")
        })

    return {
        "status": "ok",
        "total": len(parts),
        "parts": parts
    }

@app.post("/inspect")
async def inspect_model(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".rbxmx"):
        raise HTTPException(400, "กรุณาเลือกไฟล์ .rbxmx")

    data = await file.read()

    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "ไฟล์ว่างหรือมีขนาดเกิน 50 MB")

    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise HTTPException(400, "ไฟล์ XML ไม่ถูกต้อง")

    parts = []

    for item in root.iter("Item"):
        props = item.find("Properties")
        if props is None:
            continue

        values = {
            p.attrib.get("name"): p.text or ""
            for p in props
        }

        parts.append({
            "class": item.attrib.get("class"),
            "name": values.get("Name", ""),
            "referent": item.attrib.get("referent")
        })

    return {
        "status": "ok",
        "total": len(parts),
        "parts": parts
    }
