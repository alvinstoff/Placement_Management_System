from django import forms
from .files import DocumentInput
from .models import Document


class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["kind", "title", "file"]
        labels = {"kind": "Type of document"}
        help_texts = {"title": "For example, Resume for software roles"}
        widgets = {"file": DocumentInput}


class ReviewForm(forms.ModelForm):
    """Faculty decide whether a document is in order."""
    class Meta:
        model = Document
        fields = ["state", "remark"]
        labels = {"state": "Result"}
        help_texts = {"remark": "The student sees this"}

    def clean(self):
        data = super().clean()
        if data.get("state") == "rejected" and not data.get("remark"):
            self.add_error("remark", "Say what needs to change, so the student can fix it.")
        return data


class DocumentFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Title, student or roll number"}))
    kind = forms.ChoiceField(required=False, label="Type", choices=[("", "All types"), *Document.Kind.choices])
    state = forms.ChoiceField(required=False, label="Status", choices=[("", "Any status"), *Document.State.choices])
