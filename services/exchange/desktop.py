"""Compose read-only experiments with the existing exchange service."""

from api import app
from lab import router as lab
from timeline import router as replay

app.include_router(lab)

app.include_router(replay)
