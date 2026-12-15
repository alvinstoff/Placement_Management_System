"""Shared set-up: one faculty member, two students, one company and one open drive."""
import io
import shutil
import tempfile
import zipfile
from datetime import timedelta
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from accounts.models import Branch, StudentProfile, User
from documents.models import Document
from placements.models import Company, Drive

PASSWORD = "Corridor-77x"
FOLDER = tempfile.mkdtemp()


def pdf(name="resume.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 sample", "application/pdf")


def docx(name="resume.docx"):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("word/document.xml", "<x/>")
    return SimpleUploadedFile(name, out.getvalue())


def png(name="photo.png", size=(2000, 1000)):
    out = io.BytesIO()
    Image.new("RGB", size, "red").save(out, "PNG")
    return SimpleUploadedFile(name, out.getvalue(), "image/png")


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"], MEDIA_ROOT=FOLDER + "/images", STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"}, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class SiteTest(TestCase):
    def setUp(self):
        cache.clear()
        storage = Document._meta.get_field("file").storage
        keep = storage.__dict__.copy()
        storage._location = FOLDER + "/documents"
        for name in ("base_location", "location"):
            storage.__dict__.pop(name, None)
        self.addCleanup(lambda: (storage.__dict__.clear(), storage.__dict__.update(keep)))
        self.cse, self.me = Branch.objects.create(code="CSE", name="Computer Science"), Branch.objects.create(code="ME", name="Mechanical")
        self.faculty = User.objects.create_user("prof", "prof@example.com", PASSWORD, role="faculty", first_name="Latha", is_staff=True)
        self.anu, self.ben = self.student("anu", self.cse, 8.5), self.student("ben", self.me, 6)
        self.company = Company.objects.create(name="Nilgiri", industry="Software", location="Kochi")
        self.drive = self.new_drive("Engineer")
        self.resume = Document.objects.create(owner=self.anu.user, title="Resume", file=pdf())

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(FOLDER, ignore_errors=True)

    def student(self, name, branch, cgpa):
        user = User.objects.create_user(name, f"{name}@example.com", PASSWORD, first_name=name.title())
        return StudentProfile.objects.create(user=user, roll_no=name.upper(), branch=branch, batch=2027, cgpa=cgpa)

    def new_drive(self, title, days=5, **more):
        day = timezone.localdate() + timedelta(days=days)
        d = Drive.objects.create(company=self.company, title=title, package=8, location="Kochi", description="Work", batch=2027, deadline=day, drive_date=day, **{"min_cgpa": 7, **more})
        d.branches.add(self.cse)
        return d

    def enter(self, name, role=None, **more):
        return self.client.post("/accounts/login/", {"username": name, "password": PASSWORD, "role": role or ("faculty" if name == "prof" else "student"), **more})
