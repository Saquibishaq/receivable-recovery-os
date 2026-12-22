from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
    ) -> None:
        super().__init__(
            status_code=status_code,
            detail={"code": code, "message": message},
        )


def not_found(resource: str) -> AppError:
    return AppError(
        status_code=status.HTTP_404_NOT_FOUND,
        code=f"{resource.upper()}_NOT_FOUND",
        message=f"{resource.replace('_', ' ').title()} not found.",
    )


def forbidden(message: str = "You do not have permission to perform this action.") -> AppError:
    return AppError(
        status_code=status.HTTP_403_FORBIDDEN,
        code="FORBIDDEN",
        message=message,
    )


def unauthorized(message: str = "Authentication required.") -> AppError:
    return AppError(
        status_code=status.HTTP_401_UNAUTHORIZED,
        code="UNAUTHORIZED",
        message=message,
    )


def bad_request(code: str, message: str) -> AppError:
    return AppError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code=code,
        message=message,
    )


def conflict(code: str, message: str) -> AppError:
    return AppError(
        status_code=status.HTTP_409_CONFLICT,
        code=code,
        message=message,
    )
