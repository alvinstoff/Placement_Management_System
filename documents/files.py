"""Everything about checking and storing uploaded files, shared by the whole project."""
import io
import uuid
import zipfile
from pathlib import Path
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils.deconstruct import deconstructible
from PIL import Image, ImageOps

IMAGE_TYPES = {"JPEG", "PNG", "WEBP"}
DOCUMENT_TYPES = (".pdf", ".docx")


@deconstructible
class PrivateStorage(FileSystemStorage):
    """Keeps files outside the public media folder. They have no URL of their own."""

    def __init__(self):
        super().__init__(location=settings.PRIVATE_ROOT, base_url=None)


@deconstructible
class RandomName:
    """Stores every upload under a random name, so names cannot clash, be guessed or contain a path."""

    def __init__(self, folder):
        self.folder = folder

    def __call__(self, instance, filename):
        return f"{self.folder}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"

    def __eq__(self, other):
        return isinstance(other, RandomName) and self.folder == other.folder


def check_size(file, megabytes):
    if file.size > megabytes * 1024 * 1024:
        raise ValidationError(f"This file is {file.size / 1048576:.1f} MB. The limit is {megabytes} MB.")


def check_document(file):
    """Looks inside the file, because anyone can rename virus.exe to resume.pdf."""
    check_size(file, settings.MAX_DOCUMENT_MB)
    kind = Path(file.name).suffix.lower()
    if kind not in DOCUMENT_TYPES:
        raise ValidationError("Upload a PDF or Word (.docx) file.")
    file.seek(0)
    if kind == ".pdf":
        ok = file.read(5) == b"%PDF-"
    else:
        try:
            ok = "word/document.xml" in zipfile.ZipFile(file).namelist()
        except zipfile.BadZipFile:
            ok = False
    file.seek(0)
    if not ok:
        raise ValidationError(f"This is not a real {kind[1:].upper()} file. Save it again and retry.")


def check_image(file):
    check_size(file, settings.MAX_IMAGE_MB)
    try:
        file.seek(0)
        with Image.open(file) as img:
            kind, (w, h) = img.format, img.size
    except Exception:
        raise ValidationError("This image cannot be read. Upload a JPG, PNG or WebP picture.")
    finally:
        file.seek(0)
    if kind not in IMAGE_TYPES:
        raise ValidationError("Upload a JPG, PNG or WebP picture.")
    if w * h > 40_000_000:
        raise ValidationError("This picture has too many pixels. Resize it and try again.")


def shrink(file, longest=1200):
    """Saves a fresh, smaller copy. This also drops hidden data such as the place a photo was taken."""
    file.seek(0)
    with Image.open(file) as img:
        img = ImageOps.exif_transpose(img)
        img.thumbnail((longest, longest))
        clear = img.mode in ("RGBA", "LA", "P")
        out = io.BytesIO()
        img.convert("RGBA" if clear else "RGB").save(out, "PNG" if clear else "JPEG", quality=88)
    return ContentFile(out.getvalue(), name="image.png" if clear else "image.jpg")


class ShrunkImageField(models.ImageField):
    def pre_save(self, instance, add):
        file = getattr(instance, self.attname)
        if file and not file._committed:      # a new upload
            setattr(instance, self.attname, shrink(file.file))
        return super().pre_save(instance, add)


def image_field(folder):
    return ShrunkImageField(upload_to=RandomName(folder), blank=True, validators=[check_image])


def document_field(folder, **kwargs):
    return models.FileField(upload_to=RandomName(folder), storage=PrivateStorage(), validators=[check_document], **kwargs)


class ImageInput(forms.ClearableFileInput):
    """File picker with a preview. static/js/main.js fills the preview before saving."""
    template_name = "includes/image_input.html"

    def __init__(self, attrs=None):
        super().__init__({"accept": "image/jpeg,image/png,image/webp", "data-max-mb": settings.MAX_IMAGE_MB, **(attrs or {})})


class DocumentInput(forms.ClearableFileInput):
    template_name = "includes/document_input.html"

    def __init__(self, attrs=None):
        super().__init__({"accept": ".pdf,.docx", "data-max-mb": settings.MAX_DOCUMENT_MB, **(attrs or {})})
