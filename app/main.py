from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import health, contracts

app = FastAPI(title="Contract Parser API", version="1.0.0")

# Security Headers Middleware
@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self';"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Should be configured for prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Routers
app.include_router(health.router, prefix="/api/v1", tags=["Health"])
app.include_router(contracts.router, prefix="/api/v1", tags=["Contracts"])
# Include other routers here (search, annotations, webhooks, admin)

@app.get("/")
def root():
    return {"message": "Contract Parser API"}
