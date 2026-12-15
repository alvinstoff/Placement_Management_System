from django import forms
from django.utils import timezone
from accounts.models import Branch
from documents.files import DocumentInput, ImageInput
from .models import Application, Company, Drive, Notice


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ["name", "industry", "location", "website", "about", "logo"]
        widgets = {"logo": ImageInput, "about": forms.Textarea(attrs={"rows": 4}), "website": forms.URLInput(attrs={"placeholder": "https://"})}


class DriveForm(forms.ModelForm):
    class Meta:
        model = Drive
        fields = ["company", "title", "kind", "package", "location", "openings", "description", "job_file", "branches", "batch", "min_cgpa", "max_backlogs", "deadline", "drive_date", "published"]
        widgets = {"branches": forms.CheckboxSelectMultiple, "deadline": DateInput, "drive_date": DateInput, "description": forms.Textarea(attrs={"rows": 6}), "job_file": DocumentInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["company"].empty_label = "Choose a company"
        self.fields["branches"].label_from_instance = lambda b: b.name
        if not self.instance.pk:
            self.fields["batch"].initial = timezone.localdate().year + 1

    def clean(self):
        data = super().clean()
        deadline, day = data.get("deadline"), data.get("drive_date")
        if deadline and not self.instance.pk and deadline < timezone.localdate():
            self.add_error("deadline", "The last day to apply cannot be in the past.")
        if deadline and day and day < deadline:
            self.add_error("drive_date", "The drive must be on or after the last day to apply.")
        return data


class ApplyForm(forms.ModelForm):
    """A student applies with one of their own resumes."""
    class Meta:
        model = Application
        fields = ["resume", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, student, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["resume"].queryset = student.user.documents.filter(kind="resume")      # nobody else's
        self.fields["resume"].empty_label = "Choose a resume"


class DecisionForm(forms.ModelForm):
    """Faculty move an application forward."""
    class Meta:
        model = Application
        fields = ["status", "interview_at", "venue", "offer_letter"]
        widgets = {"interview_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"), "offer_letter": DocumentInput}
        help_texts = {"offer_letter": "Add this after a student is selected"}

    def clean(self):
        data = super().clean()
        if data.get("status") == "interview" and not data.get("interview_at"):
            self.add_error("interview_at", "Set the interview date and time.")
        if data.get("offer_letter") and data.get("status") != "selected":
            self.add_error("offer_letter", "Only a selected student can have an offer letter.")
        return data


class NoticeForm(forms.ModelForm):
    class Meta:
        model = Notice
        fields = ["title", "body", "image", "attachment", "pinned"]
        widgets = {"image": ImageInput, "attachment": DocumentInput, "body": forms.Textarea(attrs={"rows": 6})}


# ---- search and filter boxes

class DriveFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Job, company or place"}))
    branch = forms.ModelChoiceField(Branch.objects.all(), required=False, empty_label="All branches")
    kind = forms.ChoiceField(required=False, label="Job type", choices=[("", "All types"), *Drive.Kind.choices])
    min_package = forms.DecimalField(required=False, min_value=0, label="₹ lakh from")
    state = forms.ChoiceField(required=False, label="Show", choices=[("", "Open now"), ("closed", "Closed"), ("all", "All drives")])
    sort = forms.ChoiceField(required=False, label="Sort by", choices=[("", "Closing soonest"), ("package", "Highest package"), ("new", "Newest")])


class CompanyFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Name or place"}))
    industry = forms.ChoiceField(required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        names = Company.objects.order_by("industry").values_list("industry", flat=True).distinct()
        self.fields["industry"].choices = [("", "All industries")] + [(n, n) for n in names]


class ApplicationFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Student, roll number, job or company"}))
    drive = forms.ModelChoiceField(Drive.objects.select_related("company"), required=False, empty_label="All drives")
    branch = forms.ModelChoiceField(Branch.objects.all(), required=False, empty_label="All branches")
    status = forms.ChoiceField(required=False, choices=[("", "Any status"), *Application.Status.choices])
