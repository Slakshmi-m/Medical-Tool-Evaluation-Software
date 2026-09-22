"""Shared test helper: a small factory for synthetic event dicts, used
across the Model-layer test classes so each test file doesn't repeat the
same boilerplate."""


def ev(time_s, action, actor="Diane", status="start", action_raw=None, **extra):
    """Build a minimal structured event dict matching what
    log_parser.parse_action_log() produces."""
    event = {
        "time_s": time_s,
        "actor": actor,
        "action": action,
        "action_raw": action_raw or action,
        "status": status,
        "detail": extra.pop("detail", ""),
    }
    event.update(extra)
    return event
