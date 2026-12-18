from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from core.services import log_action
from .models import Excursion
from dataclasses import dataclass
from decimal import Decimal
from .models import Bateau, MaintenanceLog

@transaction.atomic
def close_excursion(
    excursion: Excursion,
    return_at=None,
    heures_moteur=None,
    user=None,
) -> Excursion:
    """Clôture une excursion, ajoute ses heures moteur une seule fois et journalise l'action."""
    locked = (
        Excursion.objects.select_for_update()
        .select_related("bateau")
        .get(pk=excursion.pk)
    )
    if locked.status == Excursion.Status.CLOSED:
        return locked

    if heures_moteur is not None:
        locked.heures_moteur = Decimal(str(heures_moteur))

    locked.return_at = return_at or timezone.now()
    locked.status = Excursion.Status.CLOSED

    bateau = locked.bateau
    bateau.heures_moteur_totales = bateau.heures_moteur_totales + locked.heures_moteur
    bateau.save(update_fields=["heures_moteur_totales"])
    locked.save(update_fields=["return_at", "status", "heures_moteur"])

    log_action(
        user=user,
        action="excursion_closed",
        target_model="Excursion",
        target_id=locked.pk,
        details=(
            f"Bateau {bateau.name} ({bateau.registration_number}) — "
            f"+{locked.heures_moteur} h moteur (total: {bateau.heures_moteur_totales} h)"
        ),
    )
    return locked




@dataclass
class MaintenanceAlert:
    bateau: Bateau
    last_log: MaintenanceLog | None
    current_hours: Decimal
    due_hours: Decimal | None
    remaining_hours: Decimal | None
    level: str  # "danger" | "warning" | "ok" | "none"


def get_maintenance_alerts(user, warning_threshold: Decimal = Decimal("20.00")) -> list[MaintenanceAlert]:
    bateaux = (
        Bateau.objects.filter(proprietaire=user)
        .prefetch_related("maintenances")
        .order_by("name")
    )
    alerts: list[MaintenanceAlert] = []

    for bateau in bateaux:
        last_log = bateau.maintenances.order_by("-performed_at", "-pk").first()
        current_hours = bateau.heures_moteur_totales

        if not last_log or last_log.prochaine_revision is None:
            alerts.append(
                MaintenanceAlert(
                    bateau=bateau,
                    last_log=last_log,
                    current_hours=current_hours,
                    due_hours=None,
                    remaining_hours=None,
                    level="none",
                )
            )
            continue

        due_hours = last_log.prochaine_revision
        remaining = due_hours - current_hours

        if remaining <= Decimal("0.00"):
            level = "danger"
        elif remaining <= warning_threshold:
            level = "warning"
        else:
            level = "ok"

        alerts.append(
            MaintenanceAlert(
                bateau=bateau,
                last_log=last_log,
                current_hours=current_hours,
                due_hours=due_hours,
                remaining_hours=remaining,
                level=level,
            )
        )

    return alerts