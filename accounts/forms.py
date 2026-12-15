from django import forms
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from documents.files import ImageInput
from .models import Branch, StudentProfile, User


class UserFieldsForm(forms.ModelForm):
    """Name, contact and photo: shared by students and faculty."""
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60, required=False)
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "photo"]
        widgets = {"photo": ImageInput}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Another account already uses this email.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        if phone and (sum(c.isdigit() for c in phone) < 7 or not all(c.isdigit() or c in "+- ()" for c in phone)):
            raise forms.ValidationError("Enter a phone number using digits, spaces, + or -.")
        return phone


class NewAccountForm(UserFieldsForm):
    """Adds a username and password. Used when an account is first made."""
    username = forms.RegexField(r"^[a-z0-9._-]{3,30}$", help_text="3 or more small letters, numbers, dots or dashes",
                                error_messages={"invalid": "Use 3 or more small letters, numbers, dots or dashes."})
    password = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}), help_text="At least 8 characters, not all numbers")
    password_again = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    role = None

    class Meta(UserFieldsForm.Meta):
        fields = ["first_name", "last_name", "email", "phone", "username"]

    def clean(self):
        data = super().clean()
        if data.get("password"):
            if data.get("password_again") and data["password"] != data["password_again"]:
                self.add_error("password_again", "The two passwords do not match.")
            try:
                validate_password(data["password"], User(username=data.get("username", ""), first_name=data.get("first_name", ""), email=data.get("email", "")))
            except forms.ValidationError as e:
                self.add_error("password", e)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.role
        user.is_staff = self.role == "faculty"      # lets faculty open the admin console
        user.set_password(self.cleaned_data["password"])
        user.save()
        return user


class FacultyAccountForm(NewAccountForm):
    role = "faculty"


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["roll_no", "branch", "batch", "cgpa", "backlogs", "skills"]

    def __init__(self, *args, locked=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch"].empty_label = "Choose a branch"
        self.fields["branch"].label_from_instance = lambda b: b.name
        if not self.instance.pk:
            self.fields["batch"].initial = timezone.localdate().year + 1
        if locked:      # a student cannot change marks that faculty have verified; Django ignores disabled fields
            for name in ("roll_no", "branch", "batch", "cgpa", "backlogs"):
                self.fields[name].disabled = True

    def clean_roll_no(self):
        return self.cleaned_data["roll_no"].strip().upper()


class RegisterForm(NewAccountForm):
    """Public registration. It only ever makes student accounts."""
    role = "student"

    def __init__(self, data=None, files=None, **kwargs):
        super().__init__(data, files, **kwargs)
        self.profile = StudentProfileForm(data)

    def is_valid(self):
        mine, profile = super().is_valid(), self.profile.is_valid()
        return mine and profile

    @transaction.atomic
    def save(self, commit=True):
        user = super().save()
        self.profile.instance.user = user
        self.profile.save()
        return user


class StudentFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Name, roll number or skill"}))
    branch = forms.ModelChoiceField(Branch.objects.all(), required=False, empty_label="All branches")
    batch = forms.IntegerField(required=False, label="Graduation year")
    min_cgpa = forms.DecimalField(required=False, min_value=0, max_value=10, label="CGPA at least")
    state = forms.ChoiceField(required=False, label="Show", choices=[("", "Everyone"), ("placed", "Placed"), ("unplaced", "Not placed yet"), ("unverified", "Waiting for verification"), ("closed", "Closed accounts")])
