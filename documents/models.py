from pathlib import Path
from django.conf import settings
from django.db import models
from .files import document_field


class Document(models.Model):
    """A student's file, such as a resume. Only the owner and faculty can open it."""

    class Kind(models.TextChoices):
        RESUME = "resume", "Resume"
        MARKS = "marks", "Mark sheet"
        CERTIFICATE = "certificate", "Certificate"
        OTHER = "other", "Other"

    class State(models.TextChoices):
        PENDING = "pending", "Waiting for check"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Needs a new file"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.RESUME)
    title = models.CharField(max_length=80)
    file = document_field("students")
    uploaded = models.DateTimeField(auto_now_add=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    remark = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-uploaded"]

    def __str__(self):
        return self.title

    @property
    def extension(self):
        return Path(self.file.name).suffix[1:].upper()
