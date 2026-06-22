from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException
from rest_framework import status


class DomainError(APIException):
    """Base for business rule violations."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'Operation not allowed by current state.'
    default_code = 'domain_error'


class InvalidStatusTransition(DomainError):
    default_detail = 'Invalid status transition.'
    default_code = 'invalid_transition'


class NotOrderParticipant(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = 'You are not a participant of this order.'
    default_code = 'not_participant'


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None and isinstance(exc, APIException):
        response.data = {
            'error': {
                'code': getattr(exc, 'default_code', 'error'),
                'message': str(exc.detail) if hasattr(exc, 'detail') else str(exc),
            }
        }
    return response
