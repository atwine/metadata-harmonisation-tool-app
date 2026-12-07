import copy
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import HTTPException

logger = logging.getLogger("uvicorn.error")

LOG_FILE = Path("logs") / "app.log"
LOG_FILE_BYTES = 1_000_000  # with LOG_FILE_BACKUPS older files, about 4 MB at most
LOG_FILE_BACKUPS = 3


class _KindOnlyFormatter(logging.Formatter):
    """A crash is logged with its traceback, which can hold cell values and folder paths.
    The file gets the kind of error only; the console keeps the full text."""

    def format(self, record: logging.LogRecord) -> str:
        if not record.exc_info and not record.exc_text:
            message = record.getMessage()
            if "\n" not in message.strip():
                return super().format(record)
            # The server library logs a failed start-up as one message holding a whole traceback.
            last_line = message.strip().splitlines()[-1]
            kind = last_line.split(":", 1)[0].strip()
            plain = copy.copy(record)
            plain.msg = "error text withheld (kind: %s)" % (kind if kind.replace(".", "").replace("_", "").isalnum() else "unknown")
            plain.args = None
            return super().format(plain)
        kind = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else "error"
        plain = copy.copy(record)
        plain.exc_info = None
        plain.exc_text = None
        plain.stack_info = None
        return "%s: %s" % (super().format(plain), kind)


def _not_a_refused_websocket(record: logging.LogRecord) -> bool:
    """WebSockets are off. The server warns about every attempt, and a page on another
    website can make attempts without limit, so those warnings stay out of the file."""
    message = record.getMessage()
    return not (message.startswith("Unsupported upgrade request") or message.startswith("No supported WebSocket library"))


def start_log_file() -> logging.Handler:
    """Also write what the server logs to logs/app.log, so a tester can send one file.
    The lines hold the kind of error only (see server_error and log_failure below)."""
    LOG_FILE.parent.mkdir(exist_ok=True)
    handler = RotatingFileHandler(LOG_FILE, maxBytes=LOG_FILE_BYTES, backupCount=LOG_FILE_BACKUPS, encoding="utf-8")
    handler.setFormatter(_KindOnlyFormatter("%(asctime)s %(levelname)s %(message)s"))
    # Warnings and errors only. Routine lines include the address a browser asked for, which
    # a page on another website can choose.
    handler.setLevel(logging.WARNING)
    handler.addFilter(_not_a_refused_websocket)
    logger.addHandler(handler)
    return handler


def stop_log_file(handler: logging.Handler) -> None:
    logger.removeHandler(handler)
    handler.close()

GENERIC_500 = "Something went wrong. Check the server log."


def server_error(route: str, exc: Exception) -> HTTPException:
    # Log only the route and the exception class: the message text can contain file paths or participant data.
    logger.error("500 on %s: %s", route, type(exc).__name__)
    return HTTPException(500, GENERIC_500)


CSV_UNREADABLE = (
    "Could not read this file as a CSV. Check that it is a comma-separated text file "
    "with a header row."
)


def log_failure(where: str, exc: Exception) -> None:
    """Log a failure that is not an HTTP error (a pipeline step, a skipped study).
    Same rule as server_error: class name only, never the message text."""
    logger.error("failure in %s: %s", where, type(exc).__name__)


class ConfigError(ValueError):
    """A problem with the AI settings that the app itself detected. Its message is
    written by this app (never taken from a library), so it is safe to show."""


def ai_error_message(exc: Exception) -> str:
    """Plain-language reason for a failed AI connection or call. The exception text can
    carry URLs, key fragments or file paths, so only the exception class is used."""
    if isinstance(exc, ConfigError):
        return str(exc)
    if type(exc).__name__ == "AIProviderError" and exc.__cause__ is not None:
        exc = exc.__cause__  # the retry wrapper hides the real reason; look at that instead
        if isinstance(exc, ConfigError):
            return str(exc)
    name = type(exc).__name__.lower()
    if "auth" in name or "permission" in name:
        return "The AI service rejected the API key. Check the key and try again."
    if "timeout" in name:
        return "The AI service did not answer in time. Try again, or raise the timeout."
    if "connect" in name or "connection" in name:
        return "Could not reach the AI service. Check that it is running and the address is right."
    if "notfound" in name:
        return "The AI service could not find that model or address. Check the model name."
    if "ratelimit" in name:
        return "The AI service is limiting requests. Wait a moment and try again."
    return "The AI service returned an error. Check the provider, address, model and key."
