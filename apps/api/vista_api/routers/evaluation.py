from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from vista_api.deps import get_repo
from vista_api.repository import Repository
from vista_api.schemas import EvalRun

router = APIRouter(prefix="/eval", tags=["evaluation"])


@router.get("/runs", response_model=list[EvalRun])
def eval_runs(repo: Annotated[Repository, Depends(get_repo)]) -> list[EvalRun]:
    """Saved evaluation runs. In demo mode this is one SYNTHETIC run; real runs arrive with the harness."""
    return repo.list_eval_runs()
