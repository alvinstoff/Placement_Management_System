from django.contrib.auth.models import AbstractUser, UserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from documents.files import image_field


class PlacementUserManager(UserManager):
    """Accounts made with "manage.py createsuperuser" are faculty."""

    def create_superuser(self, username, email=None, password=None, **extra):
        extra.setdefault("role", "faculty")
        return super().create_superuser(username, email, password, **extra)


class User(AbstractUser):
    """Django's own user plus a role. The role decides which pages a person can open."""

    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        FACULTY = "faculty", "Faculty (Admin)"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    phone = models.CharField(max_length=20, blank=True)
    photo = image_field("photos")

    objects = PlacementUserManager()

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def is_faculty(self):
        return self.role == self.Role.FACULTY

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def initials(self):
        return (self.first_name[:1] + self.last_name[:1] or self.username[:2]).upper()


class Branch(models.Model):
    name = models.CharField(max_length=80, unique=True)
    code = models.CharField(max_length=8, unique=True)

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "branches"

    def __str__(self):
        return self.code


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student")
    roll_no = models.CharField("roll number", max_length=20, unique=True)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="students")
    batch = models.PositiveSmallIntegerField("graduation year", validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    cgpa = models.DecimalField("CGPA", max_digits=4, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(10)])
    backlogs = models.PositiveSmallIntegerField("active backlogs", default=0, validators=[MaxValueValidator(60)])
    skills = models.CharField(max_length=200, blank=True, help_text="Separate with commas, such as Python, SQL, AutoCAD")
    verified = models.BooleanField(default=False, help_text="Faculty have checked the CGPA and backlogs")

    class Meta:
        ordering = ["roll_no"]

    def __str__(self):
        return f"{self.user} ({self.roll_no})"

    @property
    def skill_list(self):
        return [s.strip() for s in self.skills.split(",") if s.strip()]


class LoginSession(models.Model):
    """One row per signed-in browser, so faculty can see and end sessions. Points at Django's session table."""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session_key = models.CharField(max_length=40, unique=True)
    device = models.CharField(max_length=60)
    remember = models.BooleanField(default=False)
    started = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-last_seen"]


class Activity(models.Model):
    """A short log. Its newest id also tells open pages that something changed."""
    at = models.DateTimeField(auto_now_add=True)
    who = models.CharField(max_length=80)
    what = models.CharField(max_length=200)

    class Meta:
        ordering = ["-id"]
        verbose_name_plural = "activity"

    @classmethod
    def log(cls, user, what):
        cls.objects.create(who=str(user)[:80], what=what[:200])
