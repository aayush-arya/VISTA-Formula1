from fastapi import FastAPI
from pydantic import BaseModel

import vista


class Health(BaseModel):
    status: str
    version: str


app = FastAPI(title="VISTA API", version=vista.__version__)


@app.get("/health", response_model=Health, tags=["meta"])
def health() -> Health:
    return Health(status="ok", version=vista.__version__)
