from rest_framework import status
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Return uniform structured API error responses."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    detail = response.data
    if isinstance(detail, dict) and "detail" in detail and len(detail) == 1:
        message = str(detail["detail"])
        errors = None
    elif isinstance(detail, list):
        message = str(detail[0]) if detail else "Validation error"
        errors = detail
    else:
        message = "Request validation failed" if response.status_code == status.HTTP_400_BAD_REQUEST else "Error"
        errors = detail

    code = getattr(exc, "default_code", "error")
    response.data = {
        "error": {
            "code": str(code),
            "message": message,
            "details": errors,
        }
    }
    return response
