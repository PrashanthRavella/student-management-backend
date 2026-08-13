from sqlalchemy.orm import Session

from app.models.auth import AuditEvent


def add_audit_event(
    database: Session,
    *,
    action: str,
    outcome: str = "success",
    actor_user_id: int | None = None,
    target_type: str | None = None,
    target_id: int | str | None = None,
) -> None:
    database.add(
        AuditEvent(
            actor_user_id=actor_user_id,
            action=action,
            outcome=outcome,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
        )
    )
