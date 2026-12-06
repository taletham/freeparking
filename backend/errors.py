#errors the services raise. main.py turns them into HTTP responses like
#  400 {"detail": "Password must be at least 8 characters."}
#the app shows `detail` to the user word for word, so messages are written for users


class ServiceError(Exception):
    status_code = 400 #bad request: the user gave something we can't accept

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class NotLoggedInError(ServiceError):
    status_code = 401


class ForbiddenError(ServiceError):
    status_code = 403


class NotFoundError(ServiceError):
    status_code = 404


class TooManyAttemptsError(ServiceError):
    status_code = 429


class ServiceUnavailableError(ServiceError):
    status_code = 503
