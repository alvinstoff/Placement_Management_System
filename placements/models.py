from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from accounts.models import Branch, StudentProfile
from documents.files import document_field, image_field
from documents.models import Document


class Company(models.Model):
    name = models.CharField(max_length=100, unique=True)
    industry = models.CharField(max_length=60)
    location = models.CharField("head office", max_length=80)
    website = models.URLField(blank=True)
    about = models.TextField(max_length=1000, blank=True)
    logo = image_field("logos")

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name


class Drive(models.Model):
    """One job opening that a company brings to campus."""

    class Kind(models.TextChoices):
        FULL_TIME = "full_time", "Full time"
        INTERNSHIP = "internship", "Internship"
        INTERN_PPO = "intern_ppo", "Internship with job offer"

    # PROTECT: a company cannot be deleted while it has drives
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="drives")
    title = models.CharField("job title", max_length=100)
    kind = models.CharField("job type", max_length=12, choices=Kind.choices, default=Kind.FULL_TIME)
    package = models.DecimalField("package (₹ lakh a year)", max_digits=5, decimal_places=2, validators=[MinValueValidator(0.1)])
    location = models.CharField("work location", max_length=80)
    openings = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    description = models.TextField(max_length=3000)
    job_file = document_field("job_descriptions", blank=True, verbose_name="job description file")
    branches = models.ManyToManyField(Branch, related_name="drives")
    batch = models.PositiveSmallIntegerField("graduation year", validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    min_cgpa = models.DecimalField("lowest CGPA", max_digits=4, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(10)])
    max_backlogs = models.PositiveSmallIntegerField("most active backlogs", default=0)
    deadline = models.DateField("last day to apply")
    drive_date = models.DateField("date of the drive")
    published = models.BooleanField(default=True, help_text="Students see the drive only when this is on")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["deadline", "company__name"]

    def __str__(self):
        return f"{self.title}, {self.company}"

    @property
    def is_open(self):
        return self.published and self.deadline >= timezone.localdate()

    @property
    def days_left(self):
        return (self.deadline - timezone.localdate()).days

    def rules_for(self, student):
        """Each eligibility rule, what the student has, and whether it passes."""
        codes = [b.code for b in self.branches.all()]
        return [
            {"rule": "Branch: " + ", ".join(codes), "yours": student.branch.code, "ok": student.branch.code in codes},
            {"rule": f"Graduating in {self.batch}", "yours": student.batch, "ok": student.batch == self.batch},
            {"rule": f"CGPA {self.min_cgpa} or more", "yours": student.cgpa, "ok": student.cgpa >= self.min_cgpa},
            {"rule": f"{self.max_backlogs or 'No'} active backlogs{' or fewer' if self.max_backlogs else ''}", "yours": student.backlogs, "ok": student.backlogs <= self.max_backlogs},
        ]

    def is_eligible(self, student):
        return all(r["ok"] for r in self.rules_for(student))


class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = "applied", "Applied"
        SHORTLISTED = "shortlisted", "Shortlisted"
        INTERVIEW = "interview", "Interview"
        SELECTED = "selected", "Selected"
        REJECTED = "rejected", "Not selected"

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="applications")
    drive = models.ForeignKey(Drive, on_delete=models.PROTECT, related_name="applications")
    resume = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="applications")
    note = models.TextField("why you suit this role", max_length=600, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.APPLIED)
    interview_at = models.DateTimeField("interview date and time", null=True, blank=True)
    venue = models.CharField("interview place or link", max_length=200, blank=True)
    offer_letter = document_field("offers", blank=True)
    applied = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-applied"]
        constraints = [models.UniqueConstraint(fields=["student", "drive"], name="one_application_per_drive")]

    def __str__(self):
        return f"{self.student.user} for {self.drive}"

    @property
    def can_change(self):
        """A student may edit or withdraw until the deadline, unless faculty have already acted on it."""
        return self.status == self.Status.APPLIED and self.drive.is_open

    @property
    def track(self):
        """The steps shown on the progress line."""
        steps = ["applied", "shortlisted", "interview", "selected"]
        if self.status == "rejected":
            return [{"label": "Applied", "state": "done"}, {"label": "Not selected", "state": "stop"}]
        at = steps.index(self.status)
        return [{"label": self.Status(s).label, "state": "done" if i < at or s == "selected" == self.status else "now" if i == at else ""} for i, s in enumerate(steps)]

    def add_event(self, user, text):
        self.events.create(by=str(user), text=text[:200])


class ApplicationEvent(models.Model):
    """History of one application, shown to the student as a timeline."""
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="events")
    at = models.DateTimeField(auto_now_add=True)
    by = models.CharField(max_length=80)
    text = models.CharField(max_length=200)

    class Meta:
        ordering = ["-id"]


class Notice(models.Model):
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=3000)
    image = image_field("notices")
    attachment = document_field("notices", blank=True)
    pinned = models.BooleanField("keep at the top", default=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="notices")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pinned", "-created"]

    def __str__(self):
        return self.title
