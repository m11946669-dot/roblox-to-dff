# Roblox to DFF — project starter

Mobile-first frontend and a minimal FastAPI backend skeleton for a future `.rbxm` / `.rbxl` to GTA San Andreas `.dff` converter.

## Important
This repository is **not yet a working converter**. The backend intentionally returns HTTP 501 until a real pipeline is implemented. Correct conversion requires parsing Roblox files, extracting supported geometry, preserving separate instances, reading mesh UVs and accessible texture assets, creating/exporting material and texture data, and exporting DFF using a compatible Blender + DragonFF installation. A PNG color chart is not the same as a UV texture atlas; the requested car paint PNG must be generated from the actual UV/texture data.

## Run the API skeleton
```bash
cd backend
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```
Open `index.html` locally and enter the backend URL. GitHub Pages can host the frontend only; it cannot run Python, Blender, or the conversion job.

## Project goals
- Input: `.rbxm` and `.rbxl`
- Output: `.dff` plus PNG texture files
- Preserve separate model parts where supported
- Preserve colors, UV mapping, and accessible textures as closely as possible
