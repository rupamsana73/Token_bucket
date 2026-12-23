import uuid
import qrcode
from qrcode.image.svg import SvgPathImage
from django.conf import settings
from django.http import HttpResponse

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Ticket, SERVICES


@never_cache
def home(request, staff=False):
    if staff and not request.user.is_staff:
        return redirect("/login/")
    request.session.setdefault("visitor", str(uuid.uuid4()))
    return render(request, "index.html", {
        "staff": staff, "services": SERVICES, "patient_only": settings.PATIENT_ONLY,
        "patient_url": settings.PATIENT_URL if staff else "",
    })


def phone_qr(request):
    if not request.user.is_staff or not settings.PATIENT_URL:
        return HttpResponse(status=403)
    image = qrcode.make(settings.PATIENT_URL, image_factory=SvgPathImage)
    return HttpResponse(image.to_string(), content_type="image/svg+xml")


@never_cache
def state(request):
    visitor = request.session.get("visitor")
    if not visitor:
        return JsonResponse({"error": "Reload the page to start a new session."}, status=403)
    # One query gives a consistent snapshot even while the desk advances.
    from django.db.models import Q
    rows = list(Ticket.objects.filter(Q(status__in=["waiting", "serving"]) |
                                      Q(owner=visitor)).order_by("id"))
    mine = next((t for t in reversed(rows) if str(t.owner) == visitor), None)
    queues = {}
    for key, (name, room, minutes) in SERVICES.items():
        active = [t for t in rows if t.service == key and t.status in ("waiting", "serving")]
        current = next((t.code for t in active if t.status == "serving"), None)
        waiting = [t.code for t in active if t.status == "waiting"]
        ahead = waiting.index(mine.code) if mine and mine.code in waiting else len(waiting)
        queues[key] = dict(name=name, room=room, current=current, waiting=waiting,
                           ahead=ahead, minutes=(ahead + bool(current)) * minutes)
    return JsonResponse({"queues": queues, "mine": mine and dict(
        service=mine.service, code=mine.code, status=mine.status)})


def notify():
    async_to_sync(get_channel_layer().group_send)("lobby", {"type": "changed"})


@require_POST
@transaction.atomic
def change(request, action):
    visitor = request.session.get("visitor")
    key = request.POST.get("service")
    if not visitor or key not in SERVICES:
        return JsonResponse({"error": "Reload the page and try again."}, status=400)
    queue = Ticket.objects.filter(service=key)
    active = Ticket.objects.filter(owner=visitor, status__in=["waiting", "serving"])
    if action == "book":
        # SQLite BEGIN IMMEDIATE acquires the write lock before this read.
        if not active.exists():
            last = queue.order_by("-number").values_list("number", flat=True).first() or 0
            Ticket.objects.create(service=key, number=last + 1, owner=visitor)
    elif action == "cancel":
        ticket = active.filter(service=key, status="waiting").first()
        if not ticket or ticket.code != request.POST.get("code"):
            return JsonResponse({"error": "This token is no longer waiting."}, status=409)
        ticket.status = "cancelled"
        ticket.save(update_fields=["status"])
    elif action in ("call", "finish") and request.user.is_staff:
        serving = queue.filter(status="serving").first()
        expected = serving.code if serving else ""
        if request.POST.get("current") != expected:
            return JsonResponse({"error": "Another staff member updated this queue."}, status=409)
        if action == "finish" and serving:
            queue.filter(pk=serving.pk).update(status="done")
        elif action == "call" and not serving:
            first = queue.filter(status="waiting").order_by("number").first()
            if not first or first.code != request.POST.get("next"):
                return JsonResponse({"error": "The waiting list changed. Try again."}, status=409)
            queue.filter(pk=first.pk).update(status="serving")
        else:
            return JsonResponse({"error": "Refresh the queue and try again."}, status=409)
    else:
        return JsonResponse({"error": "Staff sign-in required."}, status=403)
    transaction.on_commit(notify, robust=True)
    return JsonResponse({"ok": True})


urlpatterns = [
    path("", home), path("state/", state),
    path("action/book/", change, {"action": "book"}),
    path("action/cancel/", change, {"action": "cancel"}),
]
if not settings.PATIENT_ONLY:
    urlpatterns += [
        path("desk/", home, {"staff": True}),
        path("phone.svg", phone_qr),
        path("action/call/", change, {"action": "call"}),
        path("action/finish/", change, {"action": "finish"}),
        path("login/", LoginView.as_view(template_name="login.html", next_page="/desk/")),
        path("logout/", LogoutView.as_view(next_page="/")),
    ]
