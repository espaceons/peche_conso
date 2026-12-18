from fleet.models import Excursion
from fleet.services import get_maintenance_alerts


def sidebar_context(request):
    if not request.user.is_authenticated:
        return {
            "open_excursions_count": 0,
            "maintenance_alerts_count": 0,
            "sidebar_app_name": "PecheConso",
        }

    open_count = Excursion.objects.filter(
        bateau__proprietaire=request.user,
        status=Excursion.Status.OPEN,
    ).count()

    alerts = get_maintenance_alerts(request.user)
    alerts_count = sum(1 for a in alerts if a.level in ("danger", "warning"))

    return {
        "open_excursions_count": open_count,
        "maintenance_alerts_count": alerts_count,
        "sidebar_app_name": "PecheConso",
    }