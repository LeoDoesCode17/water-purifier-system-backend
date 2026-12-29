# app/exceptions/user.py
from app.core.exception import AppException
from fastapi import status


class UserNotFoundError(AppException):
    def __init__(
        self,
        message="An unexpected error occured",
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code="APP_ERROR",
    ):
        super().__init__(message, status_code, error_code)

class DuplicateUserError(AppException):
    def __init__(
        self,
        message="An unexpected error occured",
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code="APP_ERROR",
    ):
        super().__init__(message, status_code, error_code)