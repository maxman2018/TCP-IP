"""Attach managed DB lifetime outside the existing full/non-chat runtime."""
from .managed_mysql import ManagedError, ManagedMySQL
from .nonchat_runtime import LaunchEvent, LaunchSettings, run_service


def run_managed(knowledge, chat_enabled, stop, emit, *, owner=None, check_only=False):
    owner = owner if owner is not None else ManagedMySQL()
    result = 3
    final = "MANAGED_START_FAILED"

    def forward(event):
        nonlocal final
        if event.code == "STOPPED":
            return  # DB shutdown must complete before final STOPPED
        final = event.code
        emit(event)

    try:
        db = owner.start(stop, emit)
        result = run_service(LaunchSettings(db, knowledge, chat_enabled=chat_enabled),
                             stop, forward, check_only=check_only, database_alive=owner.alive)
        if result == 0:
            final = "MANAGED_STOPPED"
    except ManagedError as exc:
        final = str(exc)
        result = 2 if final == "START_CANCELLED" else 3
    except Exception:
        final = "MANAGED_START_FAILED"
        result = 3
    finally:
        emit(LaunchEvent("MANAGED_DB_STOP"))
        try:
            owner.close()
        except ManagedError as exc:
            final, result = str(exc), 3
        except Exception:
            final, result = "MANAGED_CLEANUP_INCOMPLETE", 3
        emit(LaunchEvent(final))
    return result
