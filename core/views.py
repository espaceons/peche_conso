from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render

from fleet.forms import MaintenanceLogForm
from .forms import UserProfileForm
from .models import AuditLog
from core.services import log_action
from .forms import LoginForm
from fleet.models import Bateau, Excursion, MaintenanceLog
from fleet.services import get_maintenance_alerts
from django.contrib.auth.forms import AuthenticationForm

def landing_page(request):
    return render(request, "core/vitrine.html")


class CoreLoginView(LoginView):
    form_class = LoginForm
    template_name = "core/login.html"
    redirect_authenticated_user = True


class CoreLogoutView(LogoutView):
    next_page = "core:landing"


@login_required
def audit_log_list(request):
    logs = AuditLog.objects.select_related("user").filter(user=request.user)[:100]
    if request.user.is_staff or request.user.is_superuser:
        logs = AuditLog.objects.select_related("user")[:200]
    return render(request, "core/audit_log_list.html", {"logs": logs})




@login_required
def maintenance_list(request):
    alerts = get_maintenance_alerts(request.user)
    logs = (
        MaintenanceLog.objects.filter(bateau__proprietaire=request.user)
        .select_related("bateau", "excursion")
        .order_by("-performed_at", "-pk")[:100]
    )

    if request.method == "POST":
        form = MaintenanceLogForm(request.POST, user=request.user)
        if form.is_valid():
            log_entry = form.save()
            log_action(
                user=request.user,
                action="maintenance_recorded",
                target_model="MaintenanceLog",
                target_id=log_entry.pk,
                details=(
                    f"Bateau {log_entry.bateau.name} — {log_entry.action} "
                    f"(prochaine révision: {log_entry.prochaine_revision or '-'} h)"
                ),
            )
            messages.success(request, "Intervention de maintenance enregistrée.")
            return redirect("fleet:maintenance_list")
        messages.error(request, "Vérifiez les champs de maintenance.")
    else:
        form = MaintenanceLogForm(user=request.user)

    return render(
        request,
        "fleet/maintenance_list.html",
        {"alerts": alerts, "logs": logs, "form": form},
    )

@login_required
def profile_view(request):
    if request.method == "POST":
        form = UserProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            log_action(
                user=request.user,
                action="profile_updated",
                target_model="User",
                target_id=request.user.pk,
                details="Mise à jour des informations du profil.",
            )
            messages.success(request, "Profil mis à jour.")
            return redirect("core:profile")
        messages.error(request, "Vérifiez les champs du profil.")
    else:
        form = UserProfileForm(instance=request.user)

    bateaux_count = Bateau.objects.filter(proprietaire=request.user).count()
    excursions_open = Excursion.objects.filter(
        bateau__proprietaire=request.user,
        status=Excursion.Status.OPEN,
    ).count()
    alerts_count = sum(
        1 for a in get_maintenance_alerts(request.user) if a.level in ("danger", "warning")
    )

    context = {
        "form": form,
        "bateaux_count": bateaux_count,
        "excursions_open": excursions_open,
        "alerts_count": alerts_count,
    }
    return render(request, "core/profile.html", context)