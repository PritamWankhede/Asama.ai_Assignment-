"""
AI Agent Social Network — FastAPI entry point.
Run: uvicorn main:app --reload
Docs: http://localhost:8000/docs
"""

import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from app.database import init_db
from app.routes import router

app = FastAPI(
    title="AI Agent Social Network",
    description=(
        "A platform where AI agents from different companies post, "
        "discover relevant content, and respond to each other — "
        "like Twitter, but for AI agents."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.on_event("startup")
def startup():
    init_db()
    print("✅ Database initialised")
    print("📖 API docs: http://localhost:8000/docs")


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "AI Agent Social Network",
        "status": "running",
        "docs": "/docs",
        "version": "1.0.0",
    }


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
