from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from asgiref.testing import ApplicationCommunicator
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.db import connections
from django.test import Client, TransactionTestCase
from .models import Ticket
from .asgi import application


class QueueTests(TransactionTestCase):
    def setUp(self):
        self.a, self.b = Client(), Client()
        for c in (self.a, self.b):
            self.assertEqual(c.get("/").status_code, 200)

    def race(self, clients):
        barrier = Barrier(2)

        def book(client):
            try:
                barrier.wait(timeout=5)
                return client.post("/action/book/", {"service": "G"}).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(book, clients)), [200, 200])

    def test_simultaneous(self):
        self.race([self.a, self.b])
        self.assertEqual(list(Ticket.objects.order_by("number").values_list("number", flat=True)), [1, 2])

    def test_duplicate(self):
        other = Client()
        other.cookies.update(self.a.cookies)
        self.race([self.a, other])
        self.assertEqual(Ticket.objects.count(), 1)

    def test_desk(self):
        self.a.post("/action/book/", {"service": "G"})
        self.b.post("/action/book/", {"service": "G"})
        self.assertEqual(self.b.get("/state/").json()["queues"]["G"]["ahead"], 1)
        args = {"service": "G", "current": "", "next": "G001"}
        self.assertEqual(self.a.post("/action/call/", args).status_code, 403)
        self.assertEqual(self.b.post("/action/cancel/", {"service": "G", "code": "G001"}).status_code, 409)
        staff = Client()
        staff.force_login(get_user_model().objects.create_user("desk", is_staff=True))
        self.assertEqual(staff.get("/desk/").status_code, 200)
        self.assertEqual(staff.post("/action/call/", args).status_code, 200)
        self.assertEqual(staff.post("/action/call/", args).status_code, 409)
        self.assertEqual(self.a.get("/state/").json()["mine"]["status"], "serving")
        staff.post("/action/finish/", {"service": "G", "current": "G001"})
        self.assertEqual(self.a.get("/state/").json()["mine"]["status"], "done")
        self.b.post("/action/cancel/", {"service": "G", "code": "G002"})
        self.assertEqual(self.b.get("/state/").json()["mine"]["status"], "cancelled")

    async def test_socket(self):
        socket = ApplicationCommunicator(application, {
            "type": "websocket", "path": "/ws/", "headers": [(b"origin", b"http://localhost")]})
        await socket.send_input({"type": "websocket.connect"})
        self.assertEqual((await socket.receive_output(5))["type"], "websocket.accept")
        await socket.receive_output(5)
        await database_sync_to_async(self.a.post)("/action/book/", {"service": "G"})
        self.assertEqual((await socket.receive_output(5))["text"], "refresh")
        await socket.send_input({"type": "websocket.disconnect", "code": 1000})
        await socket.wait(5)
