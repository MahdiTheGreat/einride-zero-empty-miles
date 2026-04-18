"""Backhaul Copilot API — FastAPI application."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.schemas import (
    Candidate,
    OutreachRequest,
    OutreachResponse,
    RecentSearch,
    RecentSearchesResponse,
    SavedListResponse,
    SaveRequest,
    SearchRequest,
    SearchResponse,
)
from app.services.outreach import generate_outreach
from app.services.search import get_candidate_by_id, search
from app.services.storage import storage

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

app = FastAPI(title="Backhaul Copilot API", version="1.0.0")

# Path to built frontend assets
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "backhaul-navigator-0e9b3d7c-main" / ".output" / "public"

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "https://einride-backhaul.lovable.app",
        "https://*.lovable.app",
    ],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# --- Health ---


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


# --- Search ---


@app.post("/api/search", response_model=SearchResponse)
def api_search(req: SearchRequest) -> SearchResponse:
    return search(origin_name=req.from_, dest_name=req.to)


# --- Company detail ---


@app.get("/api/companies/{company_id}", response_model=Candidate)
def api_company(company_id: str) -> Candidate:
    cand = get_candidate_by_id(company_id)
    if cand is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": f"Company '{company_id}' not found"}})
    return cand


# --- Outreach ---


@app.post("/api/outreach/generate", response_model=OutreachResponse)
def api_outreach(req: OutreachRequest) -> OutreachResponse:
    cand = get_candidate_by_id(req.company_id)
    if cand is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": f"Company '{req.company_id}' not found"}})
    return generate_outreach(candidate=cand, tone=req.tone, lang=req.lang)


# --- Saved ---


@app.get("/api/saved", response_model=SavedListResponse)
def api_saved_list() -> SavedListResponse:
    return SavedListResponse(items=storage.list_saved())


@app.post("/api/saved")
def api_saved_add(req: SaveRequest):
    cand = get_candidate_by_id(req.company_id)
    if cand is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": f"Company '{req.company_id}' not found"}})
    storage.save_company(company=cand, draft=req.draft)
    return {"saved": True}


@app.delete("/api/saved/{company_id}")
def api_saved_remove(company_id: str):
    storage.remove_saved(company_id)
    return {"saved": False}


# --- Recent searches ---


@app.get("/api/recent-searches", response_model=RecentSearchesResponse)
def api_recent_list() -> RecentSearchesResponse:
    return RecentSearchesResponse(items=storage.list_recent_searches())


@app.post("/api/recent-searches")
def api_recent_add(req: RecentSearch):
    storage.add_recent_search(req)
    return {"ok": True}


# --- Static frontend serving (production) ---


if FRONTEND_DIR.exists():
    # Serve static assets (JS, CSS, images)
    app.mount("/_build", StaticFiles(directory=str(FRONTEND_DIR / "_build")), name="static-build")
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="static-assets")

    @app.get("/{path:path}")
    def serve_frontend(path: str):
        """Serve the SPA — try the exact file first, fall back to index.html."""
        file = FRONTEND_DIR / path
        if file.is_file():
            return FileResponse(str(file))
        index = FRONTEND_DIR / "index.html"
        if index.exists():
            return FileResponse(str(index))
        raise HTTPException(status_code=404, detail="Not found")
