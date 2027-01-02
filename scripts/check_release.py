"""Offline R0 technical checks. Run with python3 -m scripts.check_release."""
import io
import subprocess
import unittest
import sys
from pathlib import Path

from scripts.check_privacy import collect, git, scan

# Fixed historical metadata only, approved under issue #52.
ACCEPTED = frozenset({
    ("ca2ea33492f2781d6119b8d9c3644491166fbb44", "email"),
    ("476d6f2357dd221fe6410b4787da57f9720dd9f2", "email"),
    ("dbed2fd1902b1e97f76234ff2f7dca7b4f091d38", "email"),
    ("98b43a7f1cdd79a41068e149a0acf3968a93d8eb", "email"),
})


def matches_decision(findings, metadata):
    return metadata == ACCEPTED and dict(findings) == {"metadata-email": len(ACCEPTED)}


def require(ok, label):
    if not ok:
        raise SystemExit("STOP " + label)
    print("PASS", label, flush=True)


def check_fixture(data, code, output):
    result = subprocess.run([sys.executable, "-m", "contracts.v1"], input=data,
                            capture_output=True)
    return result.returncode == code and result.stdout.strip() == output


def test_modules(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_modules(item)
        else:
            yield item.__class__.__module__


def main():
    revision = git("rev-parse", "HEAD").strip()
    require(not git("status", "--porcelain", "--untracked-files=all"), "clean checkout")
    print("DEV revision", revision.decode(), flush=True)
    for scope in ("index", "head"):
        require(scan(scope) == 0, scope + " privacy")
    _, findings, metadata = collect("history")
    print("Historical findings:", sum(findings.values()), flush=True)
    require(matches_decision(findings, metadata), "exact historical scope of #52")
    suites = unittest.defaultTestLoader.discover("tests")
    required = {"test_contracts", "test_privacy", "test_release", "test_adapter",
                "test_bridge", "test_codex_probe", "test_current_session", "test_relay", "test_permissions", "test_journal", "test_review_drill", "test_collector", "test_console", "test_sessions", "test_usage", "test_costs", "test_resources", "test_dashboard", "test_retention", "test_alerts", "test_github", "test_github_sync", "test_github_audit", "test_team", "test_sizing", "test_team_ui", "test_lifecycle", "test_isolation", "test_effectiveness", "test_scheduler", "test_dispatch", "test_approvals", "test_control", "test_timeline", "test_recovery", "test_hardening", "test_resilience", "test_provider_sdk", "test_distribution", "test_pilot", "test_disconnect", "test_restart", "test_workflow", "test_releases", "test_evidence",
                "test_mac_projects", "test_mac_demo", "test_macos", "test_live_gate", "test_pilot_consent", "test_preflight", "test_integrated", "test_task_usage", "test_receipt_check", "test_subscription", "test_automatic", "test_interruption",
                "test_trial", "test_hierarchy_trial", "test_cases", "test_progress", "test_portfolio"}
    modules = set(test_modules(suites))
    require(required <= modules, "required suites discovered")
    result = unittest.TextTestRunner(stream=io.StringIO()).run(suites)
    require(result.wasSuccessful() and not result.skipped, f"{result.testsRun} tests")

    data = Path("tests/fixtures/synthetic.jsonl").read_bytes()
    for payload, label in ((data, "two projects"), (data + data, "replay")):
        require(check_fixture(payload, 0, b"records=14 unfinished=0"), label)
    truncated = b"\n".join(data.splitlines()[:5])
    require(check_fixture(truncated, 1, b"records=5 unfinished=1"), "gap rejected")
    sample = subprocess.run(["sh", "scripts/check_delivery.sh"], capture_output=True)
    require(sample.returncode == 0, "isolated delivery sample")
    require(git("rev-parse", "HEAD").strip() == revision and
            not git("status", "--porcelain", "--untracked-files=all"), "unchanged checkout")
    print("Technical checks passed. Acceptance and release authorization remain separate.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError):
        sys.exit("STOP incomplete checks")
