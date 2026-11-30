"""Errors raised by services. Routes turn them into HTTP responses."""


class ConflictError(Exception):
    """Something with the same unique value already exists (e.g. email or slug)."""


class ForbiddenError(Exception):
    """The caller is known but not allowed to do this (HTTP 403)."""


class RateLimitError(Exception):
    """Too many requests; try again after `retry_after` seconds (HTTP 429)."""

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class NotFoundError(Exception):
    """The thing doesn't exist, or isn't visible to the caller (HTTP 404)."""


class BadRequestError(Exception):
    """The request is well-formed but doesn't make sense here (HTTP 400)."""
