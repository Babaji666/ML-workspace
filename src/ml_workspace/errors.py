"""Errors that can be reported consistently by the API and CLI."""


class WorkspaceError(Exception):
    status_code = 400


class NotFound(WorkspaceError):
    status_code = 404


class Conflict(WorkspaceError):
    status_code = 409


class InvalidInput(WorkspaceError):
    status_code = 422


class IntegrityFailure(WorkspaceError):
    status_code = 500
