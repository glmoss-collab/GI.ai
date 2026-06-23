"""FastAPI entrypoint."""

import logging

from fastapi import FastAPI

from .routers import estimates, health, pricebook, projects

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="estimate-api", version="0.1.0")

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(pricebook.router)
app.include_router(estimates.router)
