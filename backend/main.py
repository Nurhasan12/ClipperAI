"""
ClipperAI Backend — FastAPI Application Entry Point
"""
import os
# pyrefly: ignore [missing-import]
from fastapi import FastAPI
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from routers.video import router as video_router

# Load environment variables
load_dotenv()

app = FastAPI(
    title="ClipperAI API",
    description="AI-powered YouTube video clipper — mengubah video panjang menjadi short-form content",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS untuk frontend Next.js
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount folder output sebagai static files (untuk preview video)
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Register routers
app.include_router(video_router)


@app.get("/")
async def root():
    return {
        "message": "🎬 ClipperAI API is running!",
        "docs": "/docs",
        "version": "1.0.0",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "gemini_key_set": bool(os.getenv("GEMINI_API_KEY")),
        "groq_key_set": bool(os.getenv("GROQ_API_KEY")),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
