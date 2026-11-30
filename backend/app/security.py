import os
from fastapi import Header, HTTPException, status


def require_access_code(x_access_code: str | None = Header(default=None)) -> None:
    expected = os.environ.get("APP_ACCESS_CODE", "")
    if not expected:
        return
    if x_access_code != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access code")
