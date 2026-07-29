"""FastAPI entrypoint."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import estimates, extract, health, projects, workflow

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="estimate-api", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_origin_regex=r"https://.*\.openai\.site",
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Cf-Access-Authenticated-User-Email"],
)

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(extract.router)
app.include_router(estimates.router)
app.include_router(workflow.router)
