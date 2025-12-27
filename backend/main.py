import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router, init_retrieval_agent
from app.api.auth_routes import router as auth_router

# Load environment variables
load_dotenv()

# Create FastAPI app
app = FastAPI(
    title="Singularity Backend",
    description="AI context aggregation backend with authentication",
    version="0.2.0"
)

# Configure CORS for extension communication
# In production, the extension ID will be known after publishing
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*",  # Allow all for now - extension will send proper headers
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router)
app.include_router(auth_router)


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    print("Starting Singularity Backend v0.2.0...")

    # Check required environment variables
    required_vars = {
        "ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY"),
        "VOYAGE_API_KEY": os.getenv("VOYAGE_API_KEY"),
        "SUPABASE_URL": os.getenv("SUPABASE_URL"),
        "SUPABASE_ANON_KEY": os.getenv("SUPABASE_ANON_KEY"),
        "SUPABASE_SERVICE_KEY": os.getenv("SUPABASE_SERVICE_KEY"),
        "SUPABASE_JWT_SECRET": os.getenv("SUPABASE_JWT_SECRET"),
    }

    missing = [k for k, v in required_vars.items() if not v]
    if missing:
        print(f"WARNING: Missing environment variables: {', '.join(missing)}")
        print("Some features may not work correctly.")
    else:
        print("All required environment variables found!")

    # Initialize retrieval agent with API keys
    anthropic_key = required_vars["ANTHROPIC_API_KEY"]
    voyage_key = required_vars["VOYAGE_API_KEY"]

    if anthropic_key and voyage_key:
        init_retrieval_agent(anthropic_key, voyage_key)
        print("Retrieval agent initialized")

    print("Backend ready!")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "Singularity Backend",
        "version": "0.2.0",
        "status": "running",
        "docs": "/docs"
    }


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")  # Changed to 0.0.0.0 for cloud deployment
    port = int(os.getenv("PORT", 8000))

    print(f"Starting server on {host}:{port}")

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )
