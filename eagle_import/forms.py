from django import forms


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_file_clean(item, initial) for item in data]
        return [single_file_clean(data, initial)]


class ProjectUploadForm(forms.Form):
    name = forms.CharField(label="Nombre del proyecto", max_length=200)
    notes = forms.CharField(label="Notas", widget=forms.Textarea, required=False)
    files = MultipleFileField(label="Exports Eagle")
