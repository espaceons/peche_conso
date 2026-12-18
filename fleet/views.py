import csv
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import DecimalField, ExpressionWrapper, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from core.services import log_action
from .forms import CaptureForm, DepenseMareeForm, ExcursionForm, MaintenanceLogForm
from .models import Bateau, Capture, DepenseMaree, Excursion, MaintenanceLog
from .services import close_excursion, get_maintenance_alerts
from .forms import BateauForm

ZERO_MONEY = Value(Decimal("0.000"), output_field=DecimalField(max_digits=12, decimal_places=3))


def _filtered_excursions_queryset(request):
    depenses_subquery = (
        DepenseMaree.objects.filter(excursion_id=OuterRef("pk"))
        .values("excursion_id")
        .annotate(total=Sum("total_montant"))
        .values("total")
    )
    recettes_subquery = (
        Capture.objects.filter(excursion_id=OuterRef("pk"))
        .values("excursion_id")
        .annotate(total=Sum("total_montant"))
        .values("total")
    )

    qs = (
        Excursion.objects.filter(bateau__proprietaire=request.user)
        .select_related("bateau")
        .annotate(
            sum_depenses=Coalesce(Subquery(depenses_subquery), ZERO_MONEY),
            sum_recettes=Coalesce(Subquery(recettes_subquery), ZERO_MONEY),
        )
        .annotate(
            benefice_net=ExpressionWrapper(
                F("sum_recettes") - F("sum_depenses"),
                output_field=DecimalField(max_digits=12, decimal_places=3),
            )
        )
    )

    status = request.GET.get("status", "").strip()
    if status in Excursion.Status.values:
        qs = qs.filter(status=status)

    bateau_id = request.GET.get("bateau", "").strip()
    if bateau_id.isdigit():
        qs = qs.filter(bateau_id=int(bateau_id), bateau__proprietaire=request.user)

    return qs, status, bateau_id


def _csv_safe(value) -> str:
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


@login_required
def excursion_list(request):
    qs, status, bateau_id = _filtered_excursions_queryset(request)

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    querystring = query_params.urlencode()

    bateaux = Bateau.objects.filter(proprietaire=request.user).order_by("name")

    context = {
        "page_obj": page_obj,
        "excursions": page_obj.object_list,
        "bateaux": bateaux,
        "status_choices": Excursion.Status.choices,
        "selected_status": status,
        "selected_bateau": bateau_id,
        "querystring": querystring,
    }
    return render(request, "fleet/excursion_list.html", context)


@login_required
def excursion_export_csv(request):
    qs, _, _ = _filtered_excursions_queryset(request)

    filename = f"excursions_{timezone.localdate().isoformat()}.csv"
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")

    writer = csv.writer(response, delimiter=";", quoting=csv.QUOTE_MINIMAL)
    writer.writerow([
        "ID",
        "Bateau",
        "Immatriculation",
        "Statut",
        "Depart",
        "Retour",
        "Zone",
        "Equipage",
        "Heures moteur",
        "Depenses (TND)",
        "Recettes (TND)",
        "Benefice net (TND)",
    ])

    for exc in qs:
        writer.writerow([
            exc.pk,
            _csv_safe(exc.bateau.name),
            _csv_safe(exc.bateau.registration_number),
            exc.get_status_display(),
            timezone.localtime(exc.depart_at).strftime("%Y-%m-%d %H:%M"),
            timezone.localtime(exc.return_at).strftime("%Y-%m-%d %H:%M") if exc.return_at else "",
            _csv_safe(exc.zone_label),
            exc.effectif_equipage,
            exc.heures_moteur,
            f"{exc.sum_depenses:.3f}",
            f"{exc.sum_recettes:.3f}",
            f"{exc.benefice_net:.3f}",
        ])

    return response


@login_required
def excursion_create(request):
    if request.method == "POST":
        form = ExcursionForm(request.POST, user=request.user)
        if form.is_valid():
            excursion = form.save()
            log_action(
                user=request.user,
                action="excursion_created",
                target_model="Excursion",
                target_id=excursion.pk,
                details=(
                    f"Bateau {excursion.bateau.name}, zone={excursion.zone_label or '-'}, "
                    f"équipage={excursion.effectif_equipage}"
                ),
            )
            messages.success(request, f"Sortie #{excursion.pk} ouverte.")
            return redirect("fleet:excursion_detail", pk=excursion.pk)
    else:
        form = ExcursionForm(user=request.user)
    return render(request, "fleet/excursion_form.html", {"form": form})


@login_required
def excursion_detail(request, pk: int):
    excursion = get_object_or_404(
        Excursion.objects.select_related("bateau").prefetch_related("depenses", "catches"),
        pk=pk,
        bateau__proprietaire=request.user,
    )
    depense_form = DepenseMareeForm()
    capture_form = CaptureForm()

    context = {
        "excursion": excursion,
        "depense_form": depense_form,
        "capture_form": capture_form,
        "total_depenses": excursion.total_depenses,
        "total_revenue": excursion.total_revenue,
        "net_benefice": excursion.net_benefice,
        "reserve_equipage": excursion.reserve_equipage,
        "par_part_equipage": excursion.par_part_equipage,
    }
    return render(request, "fleet/excursion_detail.html", context)


@login_required
@require_POST
def depense_add(request, pk: int):
    excursion = get_object_or_404(
        Excursion.objects.select_related("bateau"),
        pk=pk,
        bateau__proprietaire=request.user,
    )
    form = DepenseMareeForm(request.POST, request.FILES)
    if form.is_valid():
        depense = form.save(commit=False)
        depense.excursion = excursion
        depense.save()
        log_action(
            user=request.user,
            action="depense_added",
            target_model="DepenseMaree",
            target_id=depense.pk,
            details=(
                f"Sortie #{excursion.pk} ({excursion.bateau.name}) — "
                f"{depense.get_category_display()}: {depense.quantity} {depense.unit} "
                f"({depense.total_montant} TND)"
            ),
        )
        messages.success(request, "Dépense ajoutée.")
    else:
        messages.error(request, "Vérifiez les champs de la dépense.")
    return redirect("fleet:excursion_detail", pk=excursion.pk)


@login_required
@require_POST
def capture_add(request, pk: int):
    excursion = get_object_or_404(
        Excursion.objects.select_related("bateau"),
        pk=pk,
        bateau__proprietaire=request.user,
    )
    form = CaptureForm(request.POST)
    if form.is_valid():
        capture = form.save(commit=False)
        capture.excursion = excursion
        capture.save()
        log_action(
            user=request.user,
            action="capture_added",
            target_model="Capture",
            target_id=capture.pk,
            details=(
                f"Sortie #{excursion.pk} ({excursion.bateau.name}) — "
                f"{capture.espece}: {capture.poids_kg} kg ({capture.total_montant} TND)"
            ),
        )
        messages.success(request, "Capture enregistrée.")
    else:
        messages.error(request, "Vérifiez les champs de la capture.")
    return redirect("fleet:excursion_detail", pk=excursion.pk)


@login_required
@require_POST
def excursion_close(request, pk: int):
    excursion = get_object_or_404(
        Excursion, pk=pk, bateau__proprietaire=request.user
    )
    heures_raw = request.POST.get("heures_moteur")
    heures = heures_raw if heures_raw not in (None, "") else None
    close_excursion(excursion, heures_moteur=heures, user=request.user)
    messages.success(request, f"Sortie #{excursion.pk} clôturée et heures moteur mises à jour.")
    return redirect("fleet:excursion_detail", pk=excursion.pk)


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
            messages.success(
                request, "Intervention de maintenance enregistrée.")
            return redirect("fleet:maintenance_list")
        messages.error(request, "Vérifiez les champs de maintenance.")
    else:
        form = MaintenanceLogForm(user=request.user)

    return render(
        request,
        "fleet/maintenance_list.html",
        {"alerts": alerts, "logs": logs, "form": form},
    )
from .forms import BateauForm


@login_required
def bateau_list(request):
    bateaux = Bateau.objects.filter(proprietaire=request.user).order_by("name")
    return render(request, "fleet/bateau_list.html", {"bateaux": bateaux})


@login_required
def bateau_create(request):
    if request.method == "POST":
        form = BateauForm(request.POST)
        if form.is_valid():
            bateau = form.save(commit=False)
            bateau.proprietaire = request.user
            bateau.save()
            log_action(
                user=request.user,
                action="bateau_created",
                target_model="Bateau",
                target_id=bateau.pk,
                details=f"Ajout du bateau {bateau.name} ({bateau.registration_number})",
            )
            messages.success(request, f"Bateau « {bateau.name} » ajouté.")
            return redirect("fleet:bateau_list")
    else:
        form = BateauForm()
    return render(
        request,
        "fleet/bateau_form.html",
        {"form": form, "title": "Ajouter un bateau"},
    )


@login_required
def bateau_update(request, pk: int):
    bateau = get_object_or_404(Bateau, pk=pk, proprietaire=request.user)
    if request.method == "POST":
        form = BateauForm(request.POST, instance=bateau)
        if form.is_valid():
            bateau = form.save()
            log_action(
                user=request.user,
                action="bateau_updated",
                target_model="Bateau",
                target_id=bateau.pk,
                details=f"Mise à jour du bateau {bateau.name} ({bateau.registration_number})",
            )
            messages.success(request, f"Bateau « {bateau.name} » mis à jour.")
            return redirect("fleet:bateau_list")
    else:
        form = BateauForm(instance=bateau)
    return render(
        request,
        "fleet/bateau_form.html",
        {"form": form, "title": f"Modifier {bateau.name}"},
    )
