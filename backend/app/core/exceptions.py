from __future__ import annotations


class PlatformError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class NotFoundError(PlatformError):
    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__("not_found", f"{resource} 不存在: {resource_id}")


class ValidationError(PlatformError):
    def __init__(self, message: str) -> None:
        super().__init__("validation_error", message)

