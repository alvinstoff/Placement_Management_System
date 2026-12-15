from datetime import timedelta
from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone
from accounts.models import LoginSession, StudentProfile, User
from .base import PASSWORD, SiteTest

NEW = {"first_name": "Cara", "last_name": "Roy", "email": "cara@example.com", "phone": "0471 555 0199", "username": "cara", "password": "Lighthouse-9", "password_again": "Lighthouse-9",
       "roll_no": "c1", "batch": 2027, "cgpa": "7.5", "backlogs": 0}


class AccountTests(SiteTest):
    def test_register_makes_a_student_and_never_faculty(self):
        r = self.client.post("/accounts/register/", {**NEW, "branch": self.cse.pk, "role": "faculty", "is_staff": "on"})
        self.assertRedirects(r, "/dashboard/")
        user = User.objects.get(username="cara")
        self.assertEqual((user.role, user.is_staff, user.student.roll_no, user.student.verified), ("student", False, "C1", False))

    def test_register_shows_errors(self):
        r = self.client.post("/accounts/register/", {**NEW, "branch": self.cse.pk, "cgpa": "11", "email": "anu@example.com", "password_again": "x"})
        for text in ("less than or equal to 10", "already uses this email", "do not match"):
            self.assertContains(r, text)
        self.assertFalse(User.objects.filter(username="cara").exists())

    def test_each_role_uses_its_own_login(self):
        self.assertEqual(self.enter("anu", "faculty").status_code, 401)
        self.assertRedirects(self.enter("anu"), "/dashboard/")

    def test_login_slows_down_guessing(self):
        for _ in range(5):
            self.client.post("/accounts/login/", {"username": "anu", "password": "x", "role": "student"})
        self.assertEqual(self.enter("anu").status_code, 429)

    def test_login_returns_to_the_page_but_not_to_other_sites(self):
        self.assertRedirects(self.enter("anu", next="/documents/"), "/documents/")
        self.client.post("/accounts/logout/")
        self.assertRedirects(self.enter("anu", next="https://evil.example/"), "/dashboard/")

    def test_session_length_and_cookies(self):
        r = self.enter("anu")
        cookie = r.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["max-age"], "")      # ends with the browser
        self.assertIn("placement_entrance", r.cookies)
        key = self.client.session.session_key
        first = Session.objects.get(session_key=key).expire_date
        self.client.get("/accounts/stamp/", headers={"X-Background": "1"})
        self.assertEqual(Session.objects.get(session_key=key).expire_date, first)      # background refresh does not extend it
        self.client.get("/dashboard/")
        self.assertGreater(Session.objects.get(session_key=key).expire_date, first)
        Session.objects.filter(session_key=key).update(expire_date=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        self.assertEqual(self.enter("anu", remember="on").cookies[settings.SESSION_COOKIE_NAME]["max-age"], settings.REMEMBER_ME_AGE)

    def test_faculty_can_end_a_session_and_close_an_account(self):
        self.enter("anu")
        other = self.client_class()
        other.post("/accounts/login/", {"username": "prof", "password": PASSWORD, "role": "faculty"})
        self.assertEqual(other.get("/accounts/sessions/").status_code, 200)
        other.post(f"/accounts/sessions/{LoginSession.objects.get(user=self.anu.user).pk}/end/")
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        other.post(f"/accounts/students/{self.anu.pk}/toggle/")
        self.assertEqual(self.enter("anu").status_code, 401)

    def test_verified_marks_are_locked_for_the_student(self):
        StudentProfile.objects.filter(pk=self.anu.pk).update(verified=True)
        self.enter("anu")
        self.client.post("/accounts/profile/", {"which": "details", "first_name": "Anu", "email": "anu@example.com", "cgpa": "10", "roll_no": "X", "batch": 2027, "backlogs": 0, "branch": self.cse.pk, "skills": "SQL"})
        self.anu.refresh_from_db()
        self.assertEqual((float(self.anu.cgpa), self.anu.skills), (8.5, "SQL"))

    def test_password_change_signs_out_other_devices(self):
        self.enter("anu")
        other = self.client_class()
        other.post("/accounts/login/", {"username": "anu", "password": PASSWORD, "role": "student"})
        self.client.post("/accounts/profile/", {"which": "password", "old_password": PASSWORD, "new_password1": "Lighthouse-9", "new_password2": "Lighthouse-9"})
        self.assertEqual(self.client.get("/dashboard/").status_code, 200)
        self.assertEqual(other.get("/dashboard/").status_code, 302)

    def test_student_search_and_filters(self):
        self.enter("prof")
        for query, found in (("q=anu", ["Anu"]), (f"branch={self.me.pk}", ["Ben"]), ("min_cgpa=8", ["Anu"]), ("state=placed", []), ("q=zzz", [])):
            page = self.client.get("/accounts/students/?" + query).context["page"]
            self.assertEqual([s.user.first_name for s in page], found, query)

    def test_admin_console_is_for_faculty(self):
        self.enter("anu")
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.client.post("/accounts/logout/")
        self.enter("prof")
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        for app, names in {"accounts": ("user", "studentprofile", "branch", "loginsession", "activity"), "placements": ("company", "drive", "application", "notice"), "documents": ("document",)}.items():
            for n in names:
                self.assertEqual(self.client.get(f"/admin/{app}/{n}/").status_code, 200, n)
