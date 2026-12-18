from django import forms
from .models import Bateau, Capture, DepenseMaree, Excursion, MaintenanceLog


class ExcursionForm(forms.ModelForm):
    class Meta:
        model = Excursion
        fields = [
            "bateau",
            "depart_at",
            "zone_label",
            "effectif_equipage",
            "heures_moteur",
            "notes",
        ]
        widgets = {
            "depart_at": forms.DateTimeInput(
                attrs={"type": "datetime-local", "class": "form-control"}
            ),
            "zone_label": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Ex. Banc des Kerkennah"}
            ),
            "effectif_equipage": forms.NumberInput(
                attrs={"class": "form-control", "min": 1}
            ),
            "heures_moteur": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["bateau"].widget.attrs.setdefault("class", "form-select")
        if user is not None:
            self.fields["bateau"].queryset = Bateau.objects.filter(proprietaire=user)


class DepenseMareeForm(forms.ModelForm):
    class Meta:
        model = DepenseMaree
        fields = [
            "category",
            "quantity",
            "unit",
            "unit_price",
            "recu_photo",
            "recorded_at",
        ]
        widgets = {
            "category": forms.Select(attrs={"class": "form-select"}),
            "quantity": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
            ),
            "unit": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "L, caisse, kg..."}
            ),
            "unit_price": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.001", "min": "0"}
            ),
            "recu_photo": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "recorded_at": forms.DateTimeInput(
                attrs={"type": "datetime-local", "class": "form-control"}
            ),
        }
class MaintenanceLogForm(forms.ModelForm):
    class Meta:
        model = MaintenanceLog
        fields = [
            "bateau",
            "excursion",
            "action",
            "depenses",
            "heure_moteur_revision",
            "prochaine_revision",
            "performed_at",
        ]
        widgets = {
            "bateau": forms.Select(attrs={"class": "form-select"}),
            "excursion": forms.Select(attrs={"class": "form-select"}),
            "action": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Ex. Vidange huile, filtres"}
            ),
            "depenses": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.001", "min": "0"}
            ),
            "heure_moteur_revision": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "prochaine_revision": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "performed_at": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["bateau"].queryset = Bateau.objects.filter(proprietaire=user).order_by("name")
            self.fields["excursion"].queryset = Excursion.objects.filter(
                bateau__proprietaire=user
            ).select_related("bateau")
        self.fields["excursion"].required = False

class CaptureForm(forms.ModelForm):
    class Meta:
        model = Capture
        fields = ["espece", "poids_kg", "prix_per_kg"]
        widgets = {
            "espece": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Ex. Daurade, Sardine"}
            ),
            "poids_kg": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
            ),
            "prix_per_kg": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.001", "min": "0"}
            ),
        }
        
        
class BateauForm(forms.ModelForm):
    class Meta:
        model = Bateau
        fields = [
            "name",
            "registration_number",
            "heures_moteur_totales",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ex. Al Bahri"}),
            "registration_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ex. TN-1234-A"}),
            "heures_moteur_totales": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
        }