
import os
import re
import shutil
import tempfile
import subprocess
from pathlib import Path
from io import BytesIO
from xml.etree import ElementTree as ET

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response


app = FastAPI(
    title="Roblox to DFF Converter API",
    version="0.2.0",
    description="Roblox model inspection and conversion API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 50 * 1024 * 1024

ASSET_PROPERTIES = [
    "MeshId",
    "MeshContent",
    "TextureID",
    "TextureContent",
    "ColorMapContent",
    "RoughnessMapContent",
    "MetalnessMapContent",
    "ColorMap",
    "RoughnessMap",
    "MetalnessMap",
]


# -------------------------
# BASIC
# -------------------------

@app.get("/")
def home():
    return {
        "status": "ok",
        "name": "Roblox to DFF Converter API",
        "version": "0.2.0",
        "docs": "/docs"
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "message": "API is running"
    }


@app.get("/tools")
def tools():
    return {
        "rbx_util": shutil.which("rbx-util"),
        "status": "ready" if shutil.which("rbx-util") else "missing"
    }


# -------------------------
# FILE HELPERS
# -------------------------

async def read_upload(file: UploadFile):
    data = await file.read()

    if not data:
        raise HTTPException(
            status_code=400,
            detail="ไฟล์ว่าง"
        )

    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="ไฟล์มีขนาดเกิน 50 MB"
        )

    return data


def parse_xml(data: bytes):
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        raise HTTPException(
            status_code=400,
            detail="ไฟล์ XML ไม่ถูกต้อง"
        )


def read_properties(item):
    result = {}

    properties = item.find("Properties")

    if properties is None:
        return result

    for prop in properties:
        name = prop.attrib.get("name")

        if not name:
            continue

        value = "".join(prop.itertext()).strip()
        result[name] = value

    return result


def get_mesh_name(item, values):
    return values.get(
        "Name",
        item.attrib.get("referent", "MeshPart")
    )


def get_surface_appearance(item):
    appearances = []

    for child in item.iter("Item"):
        if child.attrib.get("class") != "SurfaceAppearance":
            continue

        values = read_properties(child)

        appearance = {}

        for key in [
            "ColorMapContent",
            "RoughnessMapContent",
            "MetalnessMapContent",
            "ColorMap",
            "RoughnessMap",
            "MetalnessMap"
        ]:
            if values.get(key):
                appearance[key] = values[key]

        if appearance:
            appearances.append(appearance)

    return appearances


def get_asset_ids(value):
    if not value:
        return []

    return re.findall(r"\d{5,}", str(value))


def check_extension(file, allowed):
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in allowed:
        raise HTTPException(
            status_code=400,
            detail="นามสกุลไฟล์ไม่ถูกต้อง"
        )

    return extension


# -------------------------
# CONVERT RBXM / RBXL
# -------------------------

@app.post("/convert")
async def convert(file: UploadFile = File(...)):
    extension = check_extension(
        file,
        [".rbxm", ".rbxl"]
    )

    data = await read_upload(file)

    if not shutil.which("rbx-util"):
        raise HTTPException(
            status_code=500,
            detail="ไม่พบ rbx-util ในเซิร์ฟเวอร์"
        )

    output_extension = (
        ".rbxmx" if extension == ".rbxm"
        else ".rbxlx"
    )

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / f"input{extension}"
            output_path = Path(temp_dir) / f"output{output_extension}"

            input_path.write_bytes(data)

            result = subprocess.run(
                [
                    "rbx-util",
                    "convert",
                    str(input_path),
                    str(output_path)
                ],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                raise HTTPException(
                    status_code=400,
                    detail="แปลงไฟล์ไม่สำเร็จ: " + (
                        result.stderr[-1500:]
                        if result.stderr
                        else "Unknown error"
                    )
                )

            if not output_path.exists():
                raise HTTPException(
                    status_code=500,
                    detail="ไม่พบไฟล์ผลลัพธ์"
                )

            output_data = output_path.read_bytes()

        return Response(
            content=output_data,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition":
                f'attachment; filename="converted{output_extension}"'
            }
        )

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=408,
            detail="ใช้เวลาแปลงไฟล์นานเกินไป"
        )


# -------------------------
# INSPECT MODEL
# -------------------------

@app.post("/inspect")
async def inspect(file: UploadFile = File(...)):
    check_extension(file, [".rbxmx", ".rbxlx"])

    data = await read_upload(file)
    root = parse_xml(data)

    parts = []

    for item in root.iter("Item"):
        parts.append({
            "class": item.attrib.get("class", ""),
            "name": get_mesh_name(
                item,
                read_properties(item)
            ),
            "referent": item.attrib.get("referent", "")
        })

    return {
        "status": "ok",
        "total": len(parts),
        "parts": parts
    }


# -------------------------
# GEOMETRY INFORMATION
# -------------------------

@app.post("/geometry")
async def geometry(file: UploadFile = File(...)):
    check_extension(file, [".rbxmx"])

    data = await read_upload(file)
    root = parse_xml(data)

    meshes = []

    for item in root.iter("Item"):
        if item.attrib.get("class") != "MeshPart":
            continue

        values = read_properties(item)

        mesh_id = (
            values.get("MeshId")
            or values.get("MeshContent")
            or ""
        )

        texture_id = (
            values.get("TextureID")
            or values.get("TextureContent")
            or ""
        )

        meshes.append({
            "name": get_mesh_name(item, values),
            "mesh": mesh_id,
            "texture": texture_id,
            "size": values.get("size", ""),
            "surface_appearance": get_surface_appearance(item)
        })

    return {
        "status": "ok",
        "mesh_count": len(meshes),
        "meshes": meshes
    }


# -------------------------
# ASSET ID CHECK
# -------------------------

@app.post("/asset-check")
async def asset_check(file: UploadFile = File(...)):
    check_extension(file, [".rbxmx"])

    data = await read_upload(file)
    root = parse_xml(data)

    asset_ids = set()

    for item in root.iter("Item"):
        values = read_properties(item)

        for key in ASSET_PROPERTIES:
            for asset_id in get_asset_ids(values.get(key, "")):
                asset_ids.add(asset_id)

    assets = []

    for asset_id in sorted(asset_ids):
        assets.append({
            "asset_id": asset_id,
            "status": "needs_access_check",
            "message": "พบ Asset ID แล้ว แต่ยังไม่ได้ดาวน์โหลด"
        })

    return {
        "status": "ok",
        "total_assets": len(assets),
        "assets": assets
    }


# -------------------------
# EXPORT INFORMATION
# -------------------------

@app.post("/export-info")
async def export_info(file: UploadFile = File(...)):
    check_extension(file, [".rbxmx"])

    data = await read_upload(file)
    root = parse_xml(data)

    meshes = []

    for item in root.iter("Item"):
        if item.attrib.get("class") != "MeshPart":
            continue

        values = read_properties(item)

        mesh_id = (
            values.get("MeshId")
            or values.get("MeshContent")
            or ""
        )

        texture_id = (
            values.get("TextureID")
            or values.get("TextureContent")
            or ""
        )

        meshes.append({
            "name": get_mesh_name(item, values),
            "mesh_id": mesh_id,
            "texture_id": texture_id,
            "size": values.get("size", ""),
            "surface_appearance": get_surface_appearance(item)
        })

    ready = (
        len(meshes) > 0
        and all(mesh.get("mesh_id") for mesh in meshes)
    )

    return {
        "status": "ok",
        "total_meshes": len(meshes),
        "ready_for_export": False,
        "mesh_ids_found": sum(
            1 for mesh in meshes if mesh["mesh_id"]
        ),
        "texture_ids_found": sum(
            1 for mesh in meshes
            if mesh["texture_id"]
            or mesh["surface_appearance"]
        ),
        "message": (
            "อ่านข้อมูล Mesh สำเร็จ"
            if ready
            else "พบ Mesh แต่ยังมีข้อมูลบางส่วนที่ต้องตรวจสอบ"
        ),
        "meshes": meshes
    }
