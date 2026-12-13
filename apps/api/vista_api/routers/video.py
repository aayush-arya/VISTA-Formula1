from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from vista_api.deps import get_repo, get_settings
from vista_api.repository import NotFoundError, Repository
from vista_api.schemas import OverlayClip
from vista_api.settings import Settings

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
def stream(clip_id: str, settings: Annotated[Settings, Depends(get_settings)]) -> FileResponse:
    """Serve local footage from the git-ignored footage folder. 404 if the file is absent."""
    _check(clip_id)
    path = settings.footage_dir / f"{clip_id}.mp4"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="no local footage for this clip")
    return FileResponse(path, media_type="video/mp4")
