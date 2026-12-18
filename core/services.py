from .models import AuditLog


def log_action(
    *,
    user,
    action: str,
    target_model: str = "",
    target_id: str | int = "",
    details: str = "",
) -> AuditLog:
    return AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        target_model=target_model,
        target_id=str(target_id) if target_id != "" else "",
        details=details,
    )