import re
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware

from routers import codebook, studies, initialise, mappings, download, ai_config, afpo
from core.afpo_lookup import refresh_ontology
from core.errors import start_log_file, stop_log_file
from storage.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path("input").mkdir(exist_ok=True)
    log_file = start_log_file()
    init_db()
    # Best-effort and async — refresh_ontology() already catches network/parse
    # errors and falls back to whatever's already loaded, and awaiting it
    # (rather than a blocking call) keeps the event loop free for other
    # startup work instead of freezing on a slow network for its timeout.
    await refresh_ontology()
    try:
        yield
    finally:
        stop_log_file(log_file)


app = FastAPI(title="Metadata Harmonisation API", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def plain_message_for_text_that_is_too_long(request: Request, exc: RequestValidationError):
    """A length limit is the one refusal a researcher meets while typing, so it gets a
    sentence. The refused text is not sent back. Every other refusal keeps FastAPI's shape."""
    errors = exc.errors()
    if errors and all(e.get("type") == "string_too_long" for e in errors):
        sentences = [
            "Too long: %s can be at most %d characters." % (str(e["loc"][-1]).replace("_", " "), e["ctx"]["max_length"])
            for e in errors
        ]
        return JSONResponse(status_code=422, content={"detail": " ".join(sentences)})
    return await request_validation_exception_handler(request, exc)

# The app's own pages, under any of this computer's three names. `npm run dev` prints
# the 127.0.0.1 one, so a page opened from that link must work too. Only the app's
# ports count (8080 the app and Docker, 5173/4173 Vite dev/preview, 8788 wrangler):
# a page from any other web server on this computer is treated like another website.
APP_FRONTEND_PORTS = ("8080", "5173", "4173", "8788")
ALLOWED_ORIGIN_REGEX = re.compile(
    r"http://(localhost|127\.0\.0\.1|\[::1\]):(" + "|".join(APP_FRONTEND_PORTS) + ")"
)
STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX.pattern,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def refuse_cross_site_writes(request: Request, call_next):
    # Browsers always send Origin on cross-site POSTs, and CORS only stops the
    # page reading the reply, not the write. Requests with no Origin (curl,
    # scripts, the test client) are not browser cross-site requests and stay allowed.
    origin = request.headers.get("origin")
    if (
        origin is not None
        and request.method in STATE_CHANGING_METHODS
        and not ALLOWED_ORIGIN_REGEX.fullmatch(origin)
    ):
        return JSONResponse({"detail": "Cross-site request refused"}, status_code=403)
    return await call_next(request)

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "::1"]


class LocalHostMiddleware(TrustedHostMiddleware):
    """TrustedHostMiddleware that also understands IPv6 literals.

    Starlette cuts the Host header at the first ":", which turns "[::1]:8000"
    into "[" and refuses it. Refusing unknown host names stops DNS rebinding.
    """

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        host = Headers(scope=scope).get("host", "").lower()
        host = host[1:].split("]")[0] if host.startswith("[") else host.split(":")[0]
        if host in self.allowed_hosts:
            return await self.app(scope, receive, send)
        await PlainTextResponse("Invalid host header", status_code=403)(scope, receive, send)


app.add_middleware(LocalHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

app.include_router(codebook.router,   prefix="/api/codebook")
app.include_router(studies.router,    prefix="/api/studies")
app.include_router(initialise.router, prefix="/api/initialise")
app.include_router(mappings.router,   prefix="/api/mappings")
app.include_router(download.router,   prefix="/api/download")
app.include_router(ai_config.router,  prefix="/api/ai-config")
app.include_router(afpo.router,       prefix="/api/afpo")
