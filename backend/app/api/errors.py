import logging
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

logger = logging.getLogger(__name__)


@contextmanager
def http_errors(status_code: int) -> Iterator[None]:
    """Report any unexpected service error as an HTTP error with the given status code."""
    try:
        yield
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Request failed: %s", exc, exc_info=status_code >= 500)
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
