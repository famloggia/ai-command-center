"""Reviewed delivery history for one issue. Never grants acceptance."""
import re
from dataclasses import dataclass

from acc.github import positive


def require(condition):
    if not condition:
        raise ValueError("invalid delivery evidence")


def revision(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{40}", value)


def source(issue, path):
    """Allow only repository-relative evidence for this issue or a check run."""
    require(type(path) is str and re.fullmatch(
        rf"(issues/{issue}(#issuecomment-[1-9][0-9]*)?|actions/runs/[1-9][0-9]*|"
        r"runs/[1-9][0-9]*|blob/[0-9a-f]{40}/docs/iteration-[0-9]{3,}\.md)", path))
    return path


@dataclass(frozen=True)
class Delivery:
    target: str
    status: str
    links: tuple
    checks: str
    supports_acceptance: bool


def review(issue, record, accepted_revision):
    require(positive(issue) and type(record) is dict
            and set(record) == {"pr", "head", "merge", "target", "events"})
    pr, head, merge = record["pr"], record["head"], record["merge"]
    target, events = record["target"], record["events"]
    require(positive(pr) and revision(head) and (merge is None or revision(merge)))
    require(target in ("DEV", "STAGING", "PRODUCTION") and type(events) is list)
    links = [(f"pull/{pr}", f"PR #{pr}"), ("commit/" + head, "Proposta " + head[:7])]
    if merge:
        links.append(("commit/" + merge, "Merge " + merge[:7]))
    checks = {}
    status = "Nessuna distribuzione registrata"
    deployed = validated = rolled_back = False
    for event in events:
        require(type(event) is dict)
        kind = event["kind"]
        fields = {"kind", "revision", "source"}
        sha = event["revision"]
        path = source(issue, event["source"])
        require(revision(sha) and sha in (head, merge))
        if kind == "check":
            require(set(event) == fields | {"name", "result"})
            name, result = event["name"], event["result"]
            require(type(name) is str and re.fullmatch(r"[a-zA-Z0-9_.-]{1,48}", name))
            require(result in ("pass", "fail", "pending"))
            checks[sha, name] = result
            label = {"pass": "superato", "fail": "fallito", "pending": "in attesa"}[result]
            links.append((path, f"{name} · {label} · {sha[:7]}"))
            continue

        require(target != "DEV" and sha == merge and not rolled_back)
        if kind == "deploy":
            require(set(event) == fields and not deployed)
            deployed = True
            status = "Distribuita, da validare"
        elif kind == "validate":
            require(set(event) == fields | {"result"} and deployed)
            require(event["result"] in ("pass", "fail"))
            validated = event["result"] == "pass"
            status = "Validata" if validated else "Validazione fallita"
        elif kind == "rollback":
            require(set(event) == fields | {"restored"} and deployed)
            restored = event["restored"]
            require(revision(restored) and restored != merge)
            rolled_back = True
            status = "Ripristino eseguito"
            links.append(("commit/" + restored, "Ripristinata " + restored[:7]))
        else:
            raise ValueError("unknown delivery event")
        links.append((path, status))

    main_checked = any(sha == merge for sha, _ in checks)
    if "fail" in checks.values():
        summary = "Controlli falliti"
    elif "pending" in checks.values():
        summary = "Controlli in attesa"
    elif not checks:
        summary = "Controlli assenti"
    elif not main_checked:
        summary = "Solo proposta verificata"
    else:
        summary = "Controlli superati"
    ready = bool(merge and merge == accepted_revision and main_checked
                 and all(value == "pass" for value in checks.values())
                 and (target == "DEV" or (validated and not rolled_back)))
    return Delivery(target, status, tuple(links), summary, ready)
