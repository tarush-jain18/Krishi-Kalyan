from typing import Any, Dict, Optional


class KrishiKalyanException(Exception):
    status_code = 500
    error_code = "INTERNAL_ERROR"
    default_message = "An unexpected error occurred"

    def __init__(
        self,
        message: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details or {}
        super().__init__(self.message)

    def to_error_response(self) -> Dict[str, Any]:
        return {
            "code": self.error_code,
            "message": self.message,
            "details": self.details,
        }


class GeminiQuotaExceeded(KrishiKalyanException):
    status_code = 429
    error_code = "GEMINI_QUOTA_EXCEEDED"


class GeminiException(KrishiKalyanException):
    status_code = 502
    error_code = "GEMINI_ERROR"


class FirestoreException(KrishiKalyanException):
    status_code = 502
    error_code = "FIRESTORE_ERROR"
    default_message = "Firestore operation failed"


class WeatherException(KrishiKalyanException):
    status_code = 502
    error_code = "WEATHER_ERROR"
    default_message = "Weather service failed"


class ToolExecutionException(KrishiKalyanException):
    status_code = 500
    error_code = "TOOL_EXECUTION_ERROR"
    default_message = "Tool execution failed"


class ContextBuilderException(KrishiKalyanException):
    status_code = 500
    error_code = "CONTEXT_BUILDER_ERROR"
    default_message = "Unable to build farmer context"


class ValidationException(KrishiKalyanException):
    status_code = 400
    error_code = "VALIDATION_ERROR"
    default_message = "Invalid request"


class AuthenticationException(KrishiKalyanException):
    status_code = 401
    error_code = "UNAUTHORIZED"
    default_message = "Missing or invalid API key"


class ServiceNotConfiguredException(KrishiKalyanException):
    status_code = 503
    error_code = "NOT_CONFIGURED"
    default_message = "This endpoint is disabled until its API key is configured"


# These two previously passed error_code/status_code to the base __init__,
# which does not accept them, so raising either one crashed with TypeError.
class TelegramMediaException(KrishiKalyanException):
    status_code = 500
    error_code = "TELEGRAM_MEDIA_ERROR"
    default_message = "Telegram media error"


class TelegramServiceException(KrishiKalyanException):
    status_code = 500
    error_code = "TELEGRAM_SERVICE_ERROR"
    default_message = "Telegram service error"
