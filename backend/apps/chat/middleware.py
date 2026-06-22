"""JWT middleware for Channels websockets.

Reads the token from the query string `?token=...` and resolves the user.
"""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser


@database_sync_to_async
def _get_user(token: str):
    from rest_framework_simplejwt.tokens import AccessToken
    from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
    from apps.users.models import User
    try:
        access = AccessToken(token)
        user_id = access['user_id']
        return User.objects.get(pk=user_id, is_active=True, is_blocked=False)
    except (InvalidToken, TokenError, User.DoesNotExist, KeyError):
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        query = parse_qs(scope.get('query_string', b'').decode('utf-8'))
        token_list = query.get('token') or []
        token = token_list[0] if token_list else None
        scope['user'] = await _get_user(token) if token else AnonymousUser()
        return await super().__call__(scope, receive, send)
