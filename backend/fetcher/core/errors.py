from fastapi import HTTPException


class FetchError(Exception):
    def __init__(self, message: str, status_code: int = 500, error_code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code


def to_http_exception(e: FetchError) -> HTTPException:
    headers = {"X-Error-Code": e.error_code} if e.error_code else None
    return HTTPException(status_code=e.status_code, detail=str(e), headers=headers)
