from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from vista_api.deps import get_repo
from vista_api.repository import NotFoundError, Repository
from vista_api.schemas import OverlayClip

router = APIRouter(prefix="/video", tags=["video"])
CLIP_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _check(clip_id: str) -> None:
    if not CLIP_ID.fullmatch(clip_id):
        raise HTTPException(status_code=422, detail="invalid clip id")


@router.get("/{clip_id}/overlay", response_model=OverlayClip)
def overlay(clip_id: str, repo: Annotated[Repository, Depends(get_repo)]) -> OverlayClip:
    _check(clip_id)
    try:
        return repo.get_overlay(clip_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{clip_id}/stream", response_class=FileResponse)
def stream(clip_id: str, repo: Annotated[Repository, Depends(get_repo)]) -> FileResponse:
    """Serve a clip listed in the local footage manifest. Never serves anything else, and never in
    demo mode. 404 if the clip or its file is absent."""
    _check(clip_id)
    found = repo.clip_file(clip_id)
    if found is None:
        raise HTTPException(status_code=404, detail="no local footage for this clip")
    path, media_type = found
    return FileResponse(path, media_type=media_type)  # supports Range requests, so seeking works
