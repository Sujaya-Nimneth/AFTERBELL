"""Compose read-only experiments with the existing exchange service."""

from api import app
from lab import router as lab

app.include_router(lab)
