from pathlib import Path
from django.core.files.uploadedfile import SimpleUploadedFile
from accounts.tests.base import SiteTest, docx, pdf, png
from documents.models import Document


class DocumentTests(SiteTest):
    def upload(self, file, title="My file"):
        return self.client.post("/documents/upload/", {"kind": "resume", "title": title, "file": file})

    def test_upload_read_replace_delete(self):
        self.enter("anu")
        self.assertRedirects(self.upload(docx()), "/documents/")
        d = Document.objects.get(title="My file")
        old = Path(d.file.path)
        self.assertTrue(old.exists())
        self.assertNotIn("resume", d.file.name)      # stored under a random name
        Document.objects.filter(pk=d.pk).update(state="verified")
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/documents/{d.pk}/edit/", {"kind": "resume", "title": "New", "file": pdf()})
        d.refresh_from_db()
        self.assertEqual((d.title, d.state, old.exists()), ("New", "pending", False))
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/documents/{d.pk}/delete/")
        self.assertFalse(Document.objects.filter(pk=d.pk).exists() or Path(d.file.path).exists())

    def test_wrong_files_are_refused(self):
        self.enter("anu")
        for file, text in ((SimpleUploadedFile("virus.exe", b"MZ"), "Upload a PDF or Word"), (SimpleUploadedFile("fake.pdf", b"MZ not a pdf"), "not a real PDF"), (SimpleUploadedFile("fake.docx", b"hello"), "not a real DOCX"),
                           (SimpleUploadedFile("big.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024)), "The limit is 5 MB")):
            self.assertContains(self.upload(file), text)
        self.assertEqual(Document.objects.count(), 1)

    def test_only_owner_and_faculty_can_open_a_file(self):
        url = f"/documents/{self.resume.pk}/open/"
        self.assertEqual(self.client.get(url).status_code, 302)
        self.enter("ben")
        for path in (url, f"/documents/{self.resume.pk}/edit/", f"/documents/{self.resume.pk}/delete/"):
            self.assertEqual(self.client.get(path).status_code, 403, path)
        self.assertEqual(self.client.get("/media/" + self.resume.file.name).status_code, 404)      # no public address either
        self.assertNotContains(self.client.get("/documents/"), "Resume</a>")
        self.client.post("/accounts/logout/")
        for name in ("anu", "prof"):
            self.enter(name)
            r = self.client.get(url)
            self.assertEqual((r.status_code, b"".join(r.streaming_content)[:5]), (200, b"%PDF-"))
            self.client.post("/accounts/logout/")

    def test_faculty_check_a_document(self):
        self.enter("prof")
        url = f"/documents/{self.resume.pk}/review/"
        self.assertContains(self.client.post(url, {"state": "rejected", "remark": ""}), "Say what needs to change")
        self.client.post(url, {"state": "rejected", "remark": "Add your phone number"})
        self.client.post("/accounts/logout/")
        self.enter("anu")
        self.assertContains(self.client.get("/documents/"), "Add your phone number")
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_photo_is_checked_and_made_smaller(self):
        self.enter("anu")
        data = {"which": "details", "first_name": "Anu", "email": "anu@example.com", "cgpa": "8.5", "roll_no": "ANU", "batch": 2027, "backlogs": 0, "branch": self.cse.pk}
        self.assertContains(self.client.post("/accounts/profile/", {**data, "photo": SimpleUploadedFile("x.png", b"not a picture")}), "bad-field")
        self.client.post("/accounts/profile/", {**data, "photo": png()})
        user = self.anu.user
        user.refresh_from_db()
        self.assertEqual((user.photo.width, user.photo.height), (1200, 600))
        self.assertContains(self.client.get("/dashboard/"), user.photo.url)
        self.assertEqual(self.client.get(user.photo.url).status_code, 200)
