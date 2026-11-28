import asyncio
import contextlib
import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.core.config import settings
from app.utils.exceptions import BaseAppException

logger = logging.getLogger("proculink")
logging.basicConfig(level=logging.INFO)


# ---------------------------------------------------------------------------
# Background job: lock pools whose quantity reached the threshold
# ---------------------------------------------------------------------------
async def _pool_lock_sweeper():
    from app.db.base import AsyncSessionLocal
    from app.services.pool_service import sweep_lockable_pools

    while True:
        await asyncio.sleep(settings.POOL_LOCK_SWEEP_SECONDS)
        try:
            async with AsyncSessionLocal() as db:
                n = await sweep_lockable_pools(db)
                if n:
                    logger.info("Pool sweep locked %d pool(s)", n)
        except Exception:  # never let the loop die
            logger.exception("Pool lock sweep failed")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_pool_lock_sweeper()) if settings.POOL_LOCK_SWEEP_SECONDS > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title=settings.PROJECT_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,  # bearer tokens, no cookies
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Exception handlers → standard error envelope
# ---------------------------------------------------------------------------
def _error(status_code: int, code: str, message: str, fields: dict | None = None) -> JSONResponse:
    err = {"code": code, "message": message}
    if fields:
        err["fields"] = fields
    return JSONResponse(status_code=status_code, content={"success": False, "data": None, "meta": None, "error": err})


@app.exception_handler(BaseAppException)
async def app_exception_handler(request: Request, exc: BaseAppException):
    return JSONResponse(status_code=exc.status_code, content=exc.to_response_dict())


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    fields = {}
    for e in exc.errors():
        loc = [str(p) for p in e.get("loc", []) if p not in ("body", "query", "path")]
        key = ".".join(loc) or "body"
        msg = e.get("msg", "Invalid value")
        fields[key] = msg.removeprefix("Value error, ")
    first = next(iter(fields.values()), "Invalid request")
    return _error(400, "VALIDATION_ERROR", first if len(fields) == 1 else "Some fields are invalid.", fields)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    codes = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 429: "RATE_LIMITED"}
    return _error(exc.status_code, codes.get(exc.status_code, "ERROR"), str(exc.detail))


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    return _error(status.HTTP_409_CONFLICT, "CONFLICT", "A record with these unique values already exists.")


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _error(500, "INTERNAL_ERROR", "Unexpected server error.")


# ---------------------------------------------------------------------------
# Routers — /api per the API spec; /api/v1 kept for existing clients
# ---------------------------------------------------------------------------
app.include_router(api_router, prefix="/api")
app.include_router(api_router, prefix="/api/v1", include_in_schema=False)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "project": settings.PROJECT_NAME}
