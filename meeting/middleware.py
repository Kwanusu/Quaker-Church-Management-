"""Authenticate in the first TLS-protected frame, never in the request URL."""
import asyncio
import json
import time

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings


@database_sync_to_async
def authenticate(raw):
    from rest_framework.exceptions import AuthenticationFailed
    from rest_framework_simplejwt.authentication import JWTAuthentication
    from rest_framework_simplejwt.exceptions import TokenError

    auth = JWTAuthentication()
    try:
        token = auth.get_validated_token(raw)
        return auth.get_user(token), token['exp']
    except (AuthenticationFailed, TokenError, KeyError, ValueError):
        return None


def credential(frame):
    text = frame.get('text', '')
    if not isinstance(text, str) or not text or len(text) > 8192:
        return None
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if isinstance(data, dict) and data.get('action') == 'authenticate':
        token = data.get('access')
        return token if isinstance(token, str) else None
    return None


class JWTAuthMiddlewareStack:
    """OriginValidator runs first. Only authenticated connections reach the router."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        connect = await receive()
        if connect['type'] != 'websocket.connect':
            return
        await send({'type': 'websocket.accept'})
        try:
            frame = await asyncio.wait_for(receive(), timeout=5)
        except asyncio.TimeoutError:
            frame = {}
        if frame.get('type') == 'websocket.disconnect':
            return
        raw = credential(frame)
        identity = await authenticate(raw) if raw else None
        if not identity:
            return await send({'type': 'websocket.close', 'code': 4401})
        user, expires = identity
        pending = True
        loop = asyncio.get_running_loop()
        interval = getattr(settings, 'SOCKET_ACCESS_CHECK_SECONDS', 15)
        deadline = loop.time() + interval

        async def events():
            nonlocal pending, deadline
            if pending:
                pending = False
                return connect
            remaining = deadline - loop.time()
            if remaining > 0:
                try:
                    return await asyncio.wait_for(receive(), remaining)
                except asyncio.TimeoutError:
                    pass
            deadline = loop.time() + interval
            return {'type': 'access.check'}

        async def forward(event):
            if event['type'] == 'websocket.accept':
                # The transport was opened above. Signal application readiness separately.
                event = {'type': 'websocket.send', 'text': '{"type":"authenticated"}'}
            await send(event)

        await self.inner(dict(scope, user=user, expires=expires), events, forward)


class AuthorizedSocket(AsyncWebsocketConsumer):
    closed = False
    renewal_requested = False

    async def close(self, code=None, reason=None):
        if not self.closed:
            self.closed = True
            await super().close(code=code, reason=reason)

    async def access_check(self, event=None):
        if self.closed:
            return
        if time.time() >= self.scope['expires']:
            return await self.close(4401)
        if not await self.authorized():
            return await self.close(4403)
        if self.scope['expires'] - time.time() <= 90 and not self.renewal_requested:
            self.renewal_requested = True
            await self.send(text_data='{"type":"renew"}')

    async def websocket_receive(self, message):
        if self.closed:
            return
        if time.time() >= self.scope['expires']:
            return await self.close(4401)
        if self.renewal_requested:
            raw = credential(message)
            if raw:
                identity = await authenticate(raw)
                if not identity or identity[0].pk != self.user.pk or identity[1] <= self.scope['expires']:
                    return await self.close(4401)
                self.scope['expires'] = identity[1]
                self.renewal_requested = False
                return await self.access_check()
        await super().websocket_receive(message)

    def current_user(self):
        from accounts.models import User
        user = User.objects.select_related('profile').filter(pk=self.user.pk, is_active=True).first()
        if user and user.password == self.user.password:
            return user
        return None
