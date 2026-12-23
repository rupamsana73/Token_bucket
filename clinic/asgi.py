import os
from django.core.asgi import get_asgi_application
from django.urls import path
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "clinic.settings")
http = get_asgi_application()


class Updates(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add("lobby", self.channel_name)
        await self.accept()
        await self.send("refresh")

    async def changed(self, event):
        await self.send("refresh")

    async def disconnect(self, code):
        await self.channel_layer.group_discard("lobby", self.channel_name)


application = ProtocolTypeRouter({
    "http": http,
    "websocket": AllowedHostsOriginValidator(URLRouter([path("ws/", Updates.as_asgi())])),
})
