"""Application errors and the handlers that turn them into the uniform error body."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("expense_tracker")


class AppError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


def _make(name: str, status: int, code: str) -> type[AppError]:
    return type(name, (AppError,), {"status_code": status, "code": code})


UnsupportedFileType = _make("UnsupportedFileType", 415, "UNSUPPORTED_FILE_TYPE")
FileTooLarge = _make("FileTooLarge", 413, "FILE_TOO_LARGE")
EmptyFile = _make("EmptyFile", 422, "EMPTY_FILE")
ParseError = _make("ParseError", 422, "UNREADABLE_FILE")
MissingColumns = _make("MissingColumns", 422, "MISSING_REQUIRED_COLUMNS")
TooManyRows = _make("TooManyRows", 422, "TOO_MANY_ROWS")
NoValidRows = _make("NoValidRows", 422, "EMPTY_AFTER_CLEANING")
DatasetNotFound = _make("DatasetNotFound", 404, "DATASET_NOT_FOUND")
ReportNotFound = _make("ReportNotFound", 404, "REPORT_NOT_FOUND")
DatasetNotCleaned = _make("DatasetNotCleaned", 409, "DATASET_NOT_CLEANED")
DatasetAlreadyCleaned = _make("DatasetAlreadyCleaned", 409, "DATASET_ALREADY_CLEANED")
InvalidFilter = _make("InvalidFilter", 422, "INVALID_FILTER")
NoDataInRange = _make("NoDataInRange", 404, "NO_DATA_IN_RANGE")


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(
            error_body(exc.code, exc.message, exc.details), status_code=exc.status_code
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        problems = [
            {
                "field": ".".join(
                    str(p) for p in e["loc"] if p not in ("body", "query", "path", "form")
                ),
                "message": e["msg"],
            }
            for e in exc.errors()
        ]
        return JSONResponse(
            error_body("VALIDATION_ERROR", "The request is not valid.", {"problems": problems}),
            status_code=422,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(error_body(code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            error_body("INTERNAL_ERROR", "Something went wrong on the server."), status_code=500
        )
