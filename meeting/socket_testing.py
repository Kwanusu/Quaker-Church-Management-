"""Exercise the real WebSocket transport and application authentication handshake."""
from channels.testing import WebsocketCommunicator


class AuthenticatedSocket(WebsocketCommunicator):
    def __init__(self, app, path, access, **kwargs):
        super().__init__(app, path, **kwargs)
        self.access = str(access or '')

    async def connect(self, timeout=2):
        connected, code = await super().connect(timeout)
        if not connected:
            return connected, code
        await self.send_json_to({'action': 'authenticate', 'access': self.access})
        event = await self.receive_output(timeout=timeout)
        if event['type'] == 'websocket.close':
            await self.disconnect()
            return False, event['code']
        assert event['text'] == '{"type":"authenticated"}', event
        return True, None
