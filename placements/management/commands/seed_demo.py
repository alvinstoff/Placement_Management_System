"""Fills an empty database with invented companies, students and files for a demonstration.

    python manage.py seed_demo            only if there are no accounts yet
    python manage.py seed_demo --reset    deletes everything first, then fills it with fresh dates

Passwords are random and are written to DEMO_CREDENTIALS.txt, which Git ignores.
"""
import io
import secrets
from datetime import datetime, time, timedelta
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.sessions.models import Session
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont
from accounts.models import Activity, Branch, LoginSession, StudentProfile, User
from documents.models import Document
from placements.models import Application, Company, Drive, Notice

BRANCHES = [("CSE", "Computer Science and Engineering"), ("AD", "Artificial Intelligence and Data Science"), ("ECE", "Electronics and Communication Engineering"), ("EEE", "Electrical and Electronics Engineering"), ("ME", "Mechanical Engineering"), ("CE", "Civil Engineering")]
COMPANIES = [   # name, industry, office, about, colour, shape
    ("Nilgiri Softworks", "Software", "Coimbatore", "Builds billing and stock software for shops across South India.", "#1f6f54", "peak"),
    ("Periyar Analytics", "Data and AI", "Kochi", "Helps transport and energy companies make sense of their data.", "#1b5fa8", "wave"),
    ("Coastline Motors", "Automotive", "Chennai", "Designs and tests parts for electric two-wheelers.", "#c43d20", "ring"),
    ("Banyan Health Tech", "Healthcare", "Bengaluru", "Makes appointment and record systems for small clinics.", "#7a3d9a", "cross"),
    ("Meenachil Power Systems", "Energy", "Thiruvananthapuram", "Plans and maintains solar plants and substations.", "#b87400", "bolt"),
    ("Stonebridge Infra", "Construction", "Hyderabad", "Builds bridges, flyovers and water projects.", "#46535c", "arch"),
]
DRIVES = [   # company, title, kind, lakh, place, openings, branches, cgpa, backlogs, days to deadline, what the job is
    (0, "Software Engineer", "full_time", 8.5, "Coimbatore", 12, "CSE AD ECE", 7, 0, 12, "Write and test features for our billing product.\n\nYou should know one programming language well, and be comfortable with databases and Git.\n\nRounds: online test, technical interview, HR interview."),
    (1, "Data Analyst", "full_time", 10, "Kochi", 6, "CSE AD ECE EEE", 7.5, 0, 20, "Clean data, build dashboards and explain what they show to clients.\n\nSQL and Python are needed. Statistics is a plus.\n\nRounds: case study, technical interview, client round."),
    (2, "Graduate Engineer Trainee", "full_time", 6.2, "Chennai", 15, "ME EEE ECE", 6.5, 1, 9, "A one-year rotation through design, testing and production.\n\nCAD experience is useful. Training is given.\n\nRounds: aptitude test, group discussion, interview."),
    (3, "Web Development Intern", "intern_ppo", 4.8, "Bengaluru", 8, "CSE AD", 6, 1, 28, "Six months on our clinic website, with a job offer for interns who do well.\n\nHTML, CSS and JavaScript are needed. Django is a plus."),
    (4, "Electrical Design Engineer", "full_time", 7, "Thiruvananthapuram", 5, "EEE ECE", 7, 0, 34, "Prepare drawings and load calculations for solar plants.\n\nSite visits about twice a month."),
    (5, "Site Engineer", "full_time", 5.5, "Hyderabad", 10, "CE", 6, 2, 16, "Supervise daily work on a flyover project, keep records and check quality.\n\nAutoCAD is needed."),
    (0, "Quality Analyst", "full_time", 6, "Coimbatore", 4, "CSE AD ECE EEE", 6, 1, -12, "Test each release, write clear bug reports and automate repeated checks."),
    (1, "Machine Learning Engineer", "full_time", 14.5, "Kochi", 2, "CSE AD", 8, 0, -25, "Build and run forecasting models for energy clients."),
]
STUDENTS = [   # name, branch, cgpa, backlogs, skills, verified
    ("Ananya Menon", "CSE", 8.64, 0, "Python, Django, SQL", 1), ("Rohit Varma", "AD", 8.91, 0, "Python, Machine learning, Statistics", 1), ("Fathima Rasheed", "ECE", 7.82, 0, "Embedded C, MATLAB", 1),
    ("Joel Thomas", "CSE", 7.10, 0, "Java, Spring, Git", 1), ("Keerthana Iyer", "EEE", 8.05, 0, "ETAP, AutoCAD Electrical", 1), ("Arjun Das", "ME", 7.36, 1, "SolidWorks, ANSYS", 1),
    ("Sneha Pillai", "CE", 8.22, 0, "AutoCAD, STAAD Pro", 1), ("Vivek Raman", "ME", 6.71, 0, "CAD, CNC", 0), ("Nadia Salim", "AD", 7.94, 0, "SQL, Power BI", 1), ("Harish Kumar", "CSE", 6.45, 1, "HTML, CSS, JavaScript", 0),
    ("Meghna George", "ECE", 8.40, 0, "Verilog, Python", 1), ("Aditya Nambiar", "EEE", 6.90, 0, "PLC, MATLAB", 1), ("Lakshmi Suresh", "CE", 7.05, 1, "AutoCAD, Surveying", 1), ("Nikhil Jacob", "CSE", 9.12, 0, "C++, Algorithms, Python", 1),
]
APPLICATIONS = [   # student, drive, status
    (0, 0, "shortlisted"), (3, 0, "applied"), (13, 0, "applied"), (10, 0, "applied"), (2, 0, "applied"), (1, 1, "interview"), (8, 1, "applied"), (10, 1, "shortlisted"), (5, 2, "shortlisted"), (7, 2, "applied"), (11, 2, "applied"),
    (9, 3, "applied"), (4, 4, "interview"), (6, 5, "applied"), (12, 5, "applied"), (0, 6, "interview"), (3, 6, "selected"), (9, 6, "rejected"), (11, 6, "selected"), (13, 7, "selected"), (1, 7, "rejected"),
]


def pdf(title, lines):
    """A small, real PDF made by hand, so sample files can be opened."""
    safe = lambda s: s.replace("\\", "").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace").decode("latin-1")
    text = f"BT /F1 22 Tf 60 770 Td ({safe(title)}) Tj /F1 12 Tf 0 -36 Td " + " ".join(f"({safe(x)}) Tj 0 -20 Td" for x in lines) + " ET"
    parts = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
             f"<< /Length {len(text)} >>\nstream\n{text}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, marks = b"%PDF-1.4\n", []
    for i, p in enumerate(parts, 1):
        marks.append(len(out))
        out += f"{i} 0 obj\n{p}\nendobj\n".encode("latin-1")
    start = len(out)
    out += f"xref\n0 {len(parts) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{m:010d} 00000 n \n".encode() for m in marks)
    return ContentFile(out + f"trailer << /Size {len(parts) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode(), name="file.pdf")


def picture(size, draw_on, background="#ffffff"):
    img = Image.new("RGB", size, background)
    draw_on(ImageDraw.Draw(img))
    out = io.BytesIO()
    img.save(out, "PNG")
    return ContentFile(out.getvalue(), name="picture.png")


def logo(color, shape):
    def draw(d):
        if shape == "peak":
            d.polygon([(40, 310), (160, 90), (230, 220), (270, 150), (360, 310)], fill=color)
        elif shape == "wave":
            for i, h in enumerate((90, 170, 120, 230)):
                d.rectangle([55 + i * 76, 310 - h, 111 + i * 76, 310], fill=color)
        elif shape == "ring":
            d.ellipse([60, 60, 340, 340], outline=color, width=46)
            d.ellipse([165, 165, 235, 235], fill=color)
        elif shape == "cross":
            d.rounded_rectangle([155, 60, 245, 340], 30, fill=color)
            d.rounded_rectangle([60, 155, 340, 245], 30, fill=color)
        elif shape == "bolt":
            d.polygon([(230, 45), (95, 225), (190, 225), (165, 355), (305, 165), (210, 165)], fill=color)
        else:
            d.rectangle([50, 110, 350, 310], fill=color)
            d.pieslice([115, 190, 285, 430], 180, 360, fill="#ffffff")
    return picture((400, 400), draw)


def poster(d):
    d.rectangle([0, 0, 900, 600], fill="#ffe08a")
    d.rectangle([0, 470, 900, 600], fill="#6b1532")
    d.text((60, 70), "Resume\nworkshop", fill="#2a0d17", font=ImageFont.load_default(120))
    d.text((60, 505), "Seminar hall, 10:00", fill="#ffffff", font=ImageFont.load_default(54))


class Command(BaseCommand):
    help = "Fill the database with invented sample records."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete every record first")

    def handle(self, *args, **options):
        if options["reset"]:
            for model in (Application, Document, Drive, Company, Notice, Activity, LoginSession, Session, StudentProfile, User, Branch):
                for row in model.objects.all():      # one by one, so uploaded files are removed too
                    row.delete()
        elif User.objects.exists():
            self.stdout.write("Accounts already exist, so no sample data was added.")
            return
        with transaction.atomic():
            self.fill()
        self.stdout.write(self.style.SUCCESS("Sample data is ready. The sign-in details are in DEMO_CREDENTIALS.txt"))

    def fill(self):
        today = timezone.localdate()
        year = today.year + 1
        passwords = {role: f"{word}-{secrets.token_hex(3)}" for role, word in (("faculty", "Faculty"), ("student", "Student"))}
        hashed = {role: make_password(p) for role, p in passwords.items()}
        branches = {code: Branch.objects.create(code=code, name=name) for code, name in BRANCHES}
        faculty = User.objects.create(username="faculty", first_name="Latha", last_name="Krishnan", email="latha.krishnan@example.com", phone="0471 555 0101", role="faculty", is_staff=True, is_superuser=True, password=hashed["faculty"])
        User.objects.create(username="faculty2", first_name="Sajan", last_name="Mathew", email="sajan.mathew@example.com", phone="0471 555 0102", role="faculty", is_staff=True, password=hashed["faculty"])

        companies = [Company.objects.create(name=n, industry=i, location=p, about=a, logo=logo(c, s), website="https://example.com") for n, i, p, a, c, s in COMPANIES]
        drives = []
        for c, title, kind, lakh, place, openings, codes, cgpa, backlogs, days, about in DRIVES:
            last = today + timedelta(days=days)
            d = Drive.objects.create(company=companies[c], title=title, kind=kind, package=lakh, location=place, openings=openings, min_cgpa=cgpa, max_backlogs=backlogs, batch=year,
                                     deadline=last, drive_date=last + timedelta(days=7), description=about, job_file=pdf(f"{title}, {companies[c]}", about.split("\n")) if c in (0, 1) else "")
            d.branches.set(branches[x] for x in codes.split())
            drives.append(d)

        students, resumes = [], []
        for n, (name, code, cgpa, backlogs, skills, verified) in enumerate(STUDENTS):
            first, last = name.split()
            username = "student" if n == 0 else first.lower()
            user = User.objects.create(username=username, first_name=first, last_name=last, email=f"{first.lower()}.{last.lower()}@example.com", phone=f"0471 555 0{110 + n}", role="student", password=hashed["student"])
            s = StudentProfile.objects.create(user=user, roll_no=f"{code}{year % 100}{n + 1:03d}", branch=branches[code], batch=year, cgpa=cgpa, backlogs=backlogs, skills=skills, verified=bool(verified))
            resumes.append(Document.objects.create(owner=user, kind="resume", title="Resume", file=pdf(name, [s.roll_no, branches[code].name, f"CGPA {cgpa}", "Skills: " + skills, "", "Sample resume for demonstration."]), state="verified" if verified else "pending"))
            if n % 4 == 0:
                Document.objects.create(owner=user, kind="marks", title="Semester 6 mark sheet", file=pdf("Mark sheet", [name, f"CGPA {cgpa}", "Sample document for demonstration."]))
            students.append(s)

        at = lambda days, hour: timezone.make_aware(datetime.combine(today + timedelta(days=days), time(hour)))
        for s, d, status in APPLICATIONS:
            a = Application.objects.create(student=students[s], drive=drives[d], resume=resumes[s], status=status, note="This role matches my project work, and I would like to learn from the team.")
            a.add_event(students[s].user, "Applied")
            if status in ("shortlisted", "interview", "selected"):
                a.add_event(faculty, "Status changed to Shortlisted")
            if status == "interview":
                a.interview_at, a.venue = at(4 + s % 3, 10 + s % 4), "Placement office, room 204"
                a.add_event(faculty, f"Interview on {timezone.localtime(a.interview_at):%d %b at %H:%M}, {a.venue}")
            elif status in ("selected", "rejected"):
                a.add_event(faculty, f"Status changed to {a.get_status_display()}")
                if status == "selected":
                    a.offer_letter = pdf("Offer letter", [str(students[s].user), str(drives[d]), f"Package: {drives[d].package} lakh a year", "Sample document for demonstration."])
            a.save()

        Notice.objects.create(title="Resume workshop this Saturday", body="Bring a printed copy of your resume. Volunteers from last year's batch will review it with you.\n\nSeats are given in the order you arrive.", image=picture((900, 600), poster), pinned=True, author=faculty)
        Notice.objects.create(title="Upload your latest mark sheet", body="Faculty verify your CGPA against the mark sheet you upload. Please add the latest one under My documents.", author=faculty)
        Notice.objects.create(title="Rules for placement drives", body="Carry your college ID. Reach the venue 30 minutes early. Once you are shortlisted you are expected to attend.", attachment=pdf("Rules for placement drives", ["1. Carry your college ID.", "2. Reach the venue 30 minutes early.", "3. Attend every round you are shortlisted for."]), author=faculty)
        Activity.log("System", "loaded the sample data")

        (settings.BASE_DIR / "DEMO_CREDENTIALS.txt").write_text(
            "PLACEMENT MANAGEMENT SYSTEM: SAMPLE SIGN-IN DETAILS\n\n"
            f"Faculty (Admin)   username: faculty   password: {passwords['faculty']}\n"
            f"Student           username: student   password: {passwords['student']}\n\n"
            "Other students use the same student password: rohit, fathima, joel, keerthana, arjun, sneha, vivek,\n"
            "nadia, harish, meghna, aditya, lakshmi, nikhil. A second faculty account is faculty2.\n\n"
            "Keep this file private. Git ignores it. Give these details to the examiner separately.\n", encoding="utf-8")
