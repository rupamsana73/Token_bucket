from django.db import models

SERVICES = {
    "G": ("General medicine", "Room 101", 10),
    "P": ("Pediatrics", "Room 102", 15),
    "D": ("Dentistry", "Room 103", 20),
}


class Ticket(models.Model):
    service = models.CharField(max_length=1)
    number = models.PositiveIntegerField()
    owner = models.UUIDField()
    status = models.CharField(max_length=12, default="waiting")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["service", "number"], name="unique_number"),
            models.UniqueConstraint(fields=["owner"], condition=models.Q(status__in=["waiting", "serving"]), name="one_active"),
            models.UniqueConstraint(fields=["service"], condition=models.Q(status="serving"), name="one_serving"),
        ]

    @property
    def code(self):
        return f"{self.service}{self.number:03d}"
