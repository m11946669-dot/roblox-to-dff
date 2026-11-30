
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import Response

app = FastAPI(title="Roblox to DFF Converter", version="0.4.0")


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
        "status": "ready" if shutil.which("rbx-util") else "missing"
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
                ["rbx-util", "convert", str(source), str(output)],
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


def read_properties(item):
    props = item.find("Properties")
    values = {}

    if props is not None:
        for prop in props:
            name = prop.attrib.get("name")
            if name:
                values[name] = "".join(prop.itertext()).strip()

    return values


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
        values = read_properties(item)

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


@app.post("/geometry")
async def inspect_geometry(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".rbxmx"):
        raise HTTPException(400, "กรุณาเลือกไฟล์ .rbxmx")

    data = await file.read()

    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "ไฟล์ว่างหรือมีขนาดเกิน 50 MB")

    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise HTTPException(400, "ไฟล์ XML ไม่ถูกต้อง")

    meshes = []

    for item in root.iter("Item"):
        if item.attrib.get("class") != "MeshPart":
            continue

        values = read_properties(item)
        textures = []

        for child in item.findall("Item"):
            if child.attrib.get("class") == "SurfaceAppearance":
                surface = read_properties(child)

                textures.append({
                    key: surface.get(key, "")
                    for key in [
                        "ColorMap",
                        "ColorMapContent",
                        "NormalMap",
                        "NormalMapContent",
                        "RoughnessMap",
                        "RoughnessMapContent",
                        "MetalnessMap",
                        "MetalnessMapContent"
                    ]
                    if surface.get(key)
                })

        meshes.append({
            "name": values.get("Name", ""),
            "mesh": values.get("MeshId") or values.get("MeshContent", ""),
            "texture": values.get("TextureID") or values.get("TextureContent", ""),
            "size": values.get("size") or values.get("Size", ""),
            "surface_appearance": textures
        })

    return {
        "status": "ok",
        "mesh_count": len(meshes),
        "meshes": meshes
    }

import re
import requests
from fastapi.responses import JSONResponse

@app.post("/asset-check")
async def asset_check(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".rbxmx"):
        raise HTTPException(400, "กรุณาเลือกไฟล์ .rbxmx")

    data = await file.read()

    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "ไฟล์ว่างหรือเกิน 50 MB")

    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise HTTPException(400, "XML ไม่ถูกต้อง")

    asset_ids = set()

    for item in root.iter("Item"):
        if item.attrib.get("class") != "MeshPart":
            continue

        values = read_properties(item)

        for key in ("MeshId", "MeshContent", "TextureID", "TextureContent"):
            value = values.get(key, "")
            match = re.search(r"rbxassetid://(\d+)", value)

            if match:
                asset_ids.add(match.group(1))

    results = []

    for asset_id in sorted(asset_ids):
        results.append({
            "asset_id": asset_id,
            "status": "needs_access_check",
            "message": "พบ Asset ID แล้ว แต่ยังไม่ได้ดาวน์โหลด"
        })

    return {
        "status": "ok",
        "total_assets": len(results),
        "assets": results
    }
@app.post("/asset-check")

@app.post("/export-info")
async def export_info(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".rbxmx"):
        raise HTTPException(400, "กรุณาเลือกไฟล์ .rbxmx")

    data = await file.read()

    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "ไฟล์ว่างหรือเกิน 50 MB")

    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise HTTPException(400, "XML ไม่ถูกต้อง")

    meshes = []

    for item in root.iter("Item"):
        if item.attrib.get("class") != "MeshPart":
            continue

        values = read_properties(item)

        meshes.append({
            "name": item.attrib.get("referent", "MeshPart"),
            "mesh_id": values.get("MeshId", ""),
            "texture_id": values.get("TextureID", ""),
            "size": values.get("size", ""),
        })

    return {
        "status": "ok",
        "total_meshes": len(meshes),
        "ready_for_export": False,
        "message": "ตรวจพบ Mesh แล้ว แต่ยังต้องแปลง Geometry และ Texture ก่อนสร้าง DFF/TXD",
        "meshes": meshes
    }
