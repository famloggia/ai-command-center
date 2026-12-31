"""Included-only policy. No receipt, balance or rate window grants permission."""
import re


class CostDenied(RuntimeError):
    """Fixed reasons only. Never include provider responses in exceptions."""


def _check_limits(limits, plan):
    if (type(limits) is not dict or limits.get("limitId") not in (None, "codex")
            or limits.get("planType") != plan):
        raise CostDenied("inconsistent Codex plan")
    credits = limits.get("credits")
    if (type(credits) is not dict or credits.get("hasCredits") is not False
            or credits.get("unlimited") is not False):
        raise CostDenied("credit fallback not excluded")
    balance = credits.get("balance")
    if balance is not None and (type(balance) is not str or not re.fullmatch(r"0(?:\.0+)?", balance)):
        raise CostDenied("ambiguous credit balance")
    if (limits.get("spendControlReached") is not False
            or limits.get("rateLimitReachedType") is not None
            or limits.get("individualLimit") is not None):
        raise CostDenied("spend or rate limit unresolved")
    for key in ("primary", "secondary"):
        window = limits.get(key)
        if window is not None:
            used = window.get("usedPercent") if type(window) is dict else None
            if type(used) is not int or not 0 <= used < 100:
                raise CostDenied("rate window exhausted or invalid")


def included(account, usage):
    """Require fresh provider authorization. Paid actions have no execution path."""
    identity = account.get("account") if type(account) is dict else None
    if type(identity) is not dict or identity.get("type") != "chatgpt":
        raise CostDenied("subscription login required")
    if type(usage) is not dict or usage.get("ordinaryUsageAllowed") is not True:
        raise CostDenied("included usage unconfirmed")
    limits = usage.get("rateLimits")
    plan = limits.get("planType") if type(limits) is dict else None
    if plan not in ("plus", "pro", "prolite") or identity.get("planType", plan) != plan:
        raise CostDenied("subscription plan unconfirmed")
    _check_limits(limits, plan)
    buckets = usage.get("rateLimitsByLimitId")
    if buckets is not None:
        if type(buckets) is not dict or "codex" not in buckets:
            raise CostDenied("Codex limits unavailable")
        _check_limits(buckets["codex"], plan)
