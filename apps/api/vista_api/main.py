from typing import Annotated

from fastapi import Depends, FastAPI

import vista
from vista_api.deps import get_repo, get_settings
from vista_api.repository import Repository
from vista_api.routers import catalog, copilot, evaluation, predict, races, video
from vista_api.schemas import Health
from vista_api.settings import Settings

app = FastAPI(title="VISTA API", version=vista.__version__)
app.include_router(races.router)
app.include_router(video.router)
app.include_router(catalog.router)
app.include_router(evaluation.router)
app.include_router(copilot.router)
app.include_router(predict.router)


@app.get("/health", response_model=Health, tags=["meta"])
def health(
    settings: Annotated[Settings, Depends(get_settings)], repo: Annotated[Repository, Depends(get_repo)]
) -> Health:
    return Health(status="ok", version=vista.__version__, data_mode=settings.data_mode, is_demo=repo.is_demo)
