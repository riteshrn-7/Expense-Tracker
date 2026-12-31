"""Domain errors. Services raise these; handlers turn them into the API error envelope."""

from typing import Any


class AppError(Exception):
    """Base class for all expected, client-facing errors."""

    status_code: int = 400
    code: str = "APP_ERROR"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class UnsupportedFileTypeError(AppError):
    status_code = 415
    code = "UNSUPPORTED_FILE_TYPE"


class FileTooLargeError(AppError):
    status_code = 413
    code = "FILE_TOO_LARGE"


class EmptyFileError(AppError):
    status_code = 422
    code = "EMPTY_FILE"


class UnreadableFileError(AppError):
    status_code = 422
    code = "UNREADABLE_FILE"


class MissingRequiredColumnsError(AppError):
    status_code = 422
    code = "MISSING_REQUIRED_COLUMNS"


class DatasetNotFoundError(AppError):
    status_code = 404
    code = "DATASET_NOT_FOUND"


class DatasetNotCleanedError(AppError):
    status_code = 409
    code = "DATASET_NOT_CLEANED"


class EmptyAfterCleaningError(AppError):
    status_code = 422
    code = "EMPTY_AFTER_CLEANING"
