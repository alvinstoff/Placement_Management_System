from datetime import timedelta
from django.utils import timezone
from accounts.tests.base import SiteTest, pdf, png
from placements.models import Application, Company, Drive, Notice


class PlacementTests(SiteTest):
    def drive_data(self, **more):
        day = (timezone.localdate() + timedelta(days=9)).isoformat()
        return {"company": self.company.pk, "title": "Analyst", "kind": "full_time", "package": "9.5", "location": "Pune", "openings": 2, "description": "Work", "branches": [self.cse.pk], "batch": 2027,
                "min_cgpa": "6", "max_backlogs": 0, "deadline": day, "drive_date": day, "published": "on", **more}

    def apply(self):
        return Application.objects.create(student=self.anu, drive=self.drive, resume=self.resume)

    def test_typing_a_faculty_address_is_refused(self):
        a = self.apply()
        faculty_pages = ["/drives/add/", f"/drives/{self.drive.pk}/edit/", f"/drives/{self.drive.pk}/delete/", "/companies/", "/companies/add/", f"/companies/{self.company.pk}/edit/", "/notices/add/",
                         "/applications/export/", "/accounts/students/", f"/accounts/students/{self.anu.pk}/", "/accounts/sessions/", "/accounts/faculty/add/"]
        for url in faculty_pages:
            self.assertRedirects(self.client.get(url), f"/accounts/login/?next={url}", msg_prefix=url)
        self.enter("ben")
        for url in faculty_pages + [f"/applications/{a.pk}/", f"/applications/{a.pk}/edit/", f"/applications/{a.pk}/withdraw/"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 403, url)
            self.assertContains(r, "You cannot open this page", status_code=403)
        self.assertEqual(self.client.post(f"/drives/{self.drive.pk}/delete/").status_code, 403)
        self.assertTrue(Drive.objects.filter(pk=self.drive.pk).exists())

    def test_all_pages_open(self):
        a = self.apply()
        Notice.objects.create(title="Hello", body="Text")
        shared = ["/", "/dashboard/", "/drives/", f"/drives/{self.drive.pk}/", "/applications/", f"/applications/{a.pk}/", "/notices/", "/documents/", "/accounts/profile/"]
        for name, pages in (("anu", shared + [f"/applications/{a.pk}/edit/", "/documents/upload/"]),
                            ("prof", shared + ["/companies/", f"/companies/{self.company.pk}/", "/accounts/students/", f"/accounts/students/{self.anu.pk}/", f"/accounts/students/{self.anu.pk}/edit/", "/accounts/sessions/", "/accounts/faculty/add/", "/drives/add/"])):
            self.enter(name)
            for url in pages:
                self.assertEqual(self.client.get(url).status_code, 200, f"{name} {url}")
            self.client.post("/accounts/logout/")
        for url in ("/", "/drives/", "/notices/", "/accounts/login/", "/accounts/register/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get("/nothing/"), "nothing at this address", status_code=404)

    def test_drive_create_update_delete(self):
        self.enter("prof")
        self.client.post("/drives/add/", self.drive_data(job_file=pdf()))
        d = Drive.objects.get(title="Analyst")
        self.assertEqual(self.client.get(f"/drives/{d.pk}/file/").status_code, 200)
        self.client.post(f"/drives/{d.pk}/edit/", self.drive_data(title="Senior analyst"))
        d.refresh_from_db()
        self.assertEqual(d.title, "Senior analyst")
        self.client.post(f"/drives/{d.pk}/delete/")
        self.assertFalse(Drive.objects.filter(pk=d.pk).exists())

    def test_drive_form_errors(self):
        self.enter("prof")
        today = timezone.localdate()
        r = self.client.post("/drives/add/", self.drive_data(deadline=(today - timedelta(days=1)).isoformat(), drive_date=(today - timedelta(days=2)).isoformat(), min_cgpa=12))
        for text in ("cannot be in the past", "on or after the last day", "less than or equal to 10"):
            self.assertContains(r, text)

    def test_records_in_use_cannot_be_deleted(self):
        self.apply()
        self.enter("prof")
        self.assertContains(self.client.post(f"/drives/{self.drive.pk}/delete/", follow=True), "has applications")
        self.assertContains(self.client.post(f"/companies/{self.company.pk}/delete/", follow=True), "has drives")
        self.client.post("/accounts/logout/")
        self.enter("anu")
        self.assertContains(self.client.post(f"/documents/{self.resume.pk}/delete/", follow=True), "attached to an application")

    def test_company_logo_upload(self):
        self.enter("prof")
        self.client.post("/companies/add/", {"name": "Banyan", "industry": "Health", "location": "Goa", "logo": png()})
        self.assertContains(self.client.get("/companies/"), Company.objects.get(name="Banyan").logo.url)

    def test_search_and_filters(self):
        closed, draft = self.new_drive("Old job", days=-3), self.new_drive("Secret", published=False)
        low = self.new_drive("Intern", kind="internship")
        Drive.objects.filter(pk=low.pk).update(package=3)
        titles = lambda q: {d.title for d in self.client.get("/drives/?" + q).context["page"]}
        self.assertEqual(titles(""), {"Engineer", "Intern"})
        self.assertEqual(titles("state=closed"), {closed.title})
        self.assertEqual(titles("min_package=5"), {"Engineer"})
        self.assertEqual(titles("kind=internship"), {"Intern"})
        self.assertEqual(titles(f"branch={self.me.pk}"), set())
        self.assertEqual(titles("q=engin"), {"Engineer"})
        self.assertEqual(self.client.get(f"/drives/{draft.pk}/").status_code, 404)
        self.enter("ben")
        self.assertEqual(titles("eligible=1"), set())

    def test_apply_edit_withdraw(self):
        self.enter("anu")
        url = f"/drives/{self.drive.pk}/apply/"
        self.client.post(url, {"resume": self.resume.pk, "note": "Hello"})
        a = Application.objects.get()
        self.assertEqual(a.events.count(), 1)
        self.assertContains(self.client.post(url, {"resume": self.resume.pk}, follow=True), "already applied")
        self.client.post(f"/applications/{a.pk}/edit/", {"resume": self.resume.pk, "note": "Changed"})
        a.refresh_from_db()
        self.assertEqual(a.note, "Changed")
        Application.objects.filter(pk=a.pk).update(status="shortlisted")
        self.assertEqual(self.client.post(f"/applications/{a.pk}/withdraw/").status_code, 403)      # faculty are working on it
        Application.objects.filter(pk=a.pk).update(status="applied")
        self.client.post(f"/applications/{a.pk}/withdraw/")
        self.assertEqual(Application.objects.count(), 0)

    def test_rules_are_enforced_on_the_server(self):
        self.enter("ben")      # wrong branch and low CGPA
        self.assertContains(self.client.post(f"/drives/{self.drive.pk}/apply/", {"resume": self.resume.pk}, follow=True), "do not meet")
        self.client.post("/accounts/logout/")
        self.enter("anu")
        closed = self.new_drive("Old", days=-1)
        self.assertContains(self.client.post(f"/drives/{closed.pk}/apply/", {"resume": self.resume.pk}, follow=True), "closed")
        self.resume.owner = self.ben.user
        self.resume.save()
        self.anu.user.documents.create(title="Mine", kind="resume", file=pdf())
        self.client.post(f"/drives/{self.drive.pk}/apply/", {"resume": self.resume.pk})      # someone else's resume
        self.assertEqual(Application.objects.count(), 0)

    def test_faculty_decision_and_offer(self):
        a = self.apply()
        self.enter("prof")
        url = f"/applications/{a.pk}/"
        self.assertContains(self.client.post(url, {"status": "interview"}), "Set the interview date")
        self.assertContains(self.client.post(url, {"status": "applied", "offer_letter": pdf()}), "Only a selected student")
        self.client.post(url, {"status": "selected", "offer_letter": pdf()})
        a.refresh_from_db()
        self.assertEqual((a.status, a.events.count()), ("selected", 2))
        self.client.post("/accounts/logout/")
        self.enter("ben")
        self.assertEqual(self.client.get(url + "offer/").status_code, 403)
        self.client.post("/accounts/logout/")
        self.enter("anu")
        self.assertEqual(self.client.get(url + "offer/").status_code, 200)
        self.client.post(url, {"status": "rejected"})      # a student cannot decide
        a.refresh_from_db()
        self.assertEqual(a.status, "selected")

    def test_shortlist_many_and_export(self):
        a = self.apply()
        self.enter("prof")
        self.client.post(f"/drives/{self.drive.pk}/bulk/", {"pick": [a.pk], "status": "shortlisted"})
        a.refresh_from_db()
        self.assertEqual(a.status, "shortlisted")
        self.assertContains(self.client.get("/applications/export/?status=shortlisted"), "ANU")
        self.assertNotContains(self.client.get("/applications/export/?status=rejected"), "ANU")

    def test_session_remembers_recent_drives(self):
        self.enter("anu")
        self.client.get(f"/drives/{self.drive.pk}/")
        self.assertContains(self.client.get("/dashboard/"), "You looked at")

    def test_notice_with_picture(self):
        self.enter("prof")
        self.client.post("/notices/add/", {"title": "Workshop", "body": "<script>alert(1)</script>", "image": png(), "attachment": pdf()})
        n = Notice.objects.get()
        self.client.post("/accounts/logout/")
        page = self.client.get("/notices/")
        self.assertContains(page, n.image.url)
        self.assertNotContains(page, "<script>alert")
        self.assertEqual(self.client.get(f"/notices/{n.pk}/file/").status_code, 302)
