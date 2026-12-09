import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routers import auth, polls
from app.services.exceptions import ServiceError

logger = logging.getLogger(__name__)

app = FastAPI(title="Community Polls and Decisions API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(ServiceError)
async def service_error_handler(request: Request, exc: ServiceError):
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Turn Pydantic's error list into one readable message, e.g. "options: List should have at least 2 items"."""
    messages = []
    for error in exc.errors():
        # Skip the "body" / "query" prefix in the location
        location = ".".join(str(part) for part in error["loc"][1:]) or "request"
        message = error["msg"].removeprefix("Value error, ")
        messages.append(f"{location}: {message}")
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages)})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    # Log the real error on the server, never send the stack trace to the client
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(auth.router)
app.include_router(polls.router)


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
