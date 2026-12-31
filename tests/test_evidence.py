import unittest

from acc.evidence import review
from acc.releases import render, summarize

HEAD, MAIN, OLD = "a" * 40, "b" * 40, "c" * 40
CHECK = dict(kind="check", name="release", result="pass", revision=MAIN, source="issues/28")
DEPLOY = dict(kind="deploy", revision=MAIN, source="actions/runs/10")
VALID = dict(DEPLOY, kind="validate", result="pass", source="issues/28#issuecomment-99")
BACK = dict(DEPLOY, kind="rollback", restored=OLD, source="actions/runs/11")


def record(*events, target="DEV"):
    return dict(pr=81, head=HEAD, merge=MAIN, target=target, events=list(events))


def sample(delivery, **changes):
    row = dict(id=28, title="Example", state="DONE", verified=True, revision=MAIN,
               release="R4", eligible=True, delivery=delivery)
    row.update(changes)
    return dict(iteration=33, date="2026-12-31", focus=[28], items=[row])


def totals(data):
    return summarize(data)[0][0][1]


class DeliveryEvidenceTests(unittest.TestCase):
    def test_merge_alone_does_not_count(self):
        scores = totals(sample(record()))
        self.assertEqual((scores["done"], scores["unverified"], scores["remaining"]), (0, 1, 1))

    def test_proposal_checks_cannot_replace_main_tests(self):
        self.assertEqual(totals(sample(record(dict(CHECK, revision=HEAD))))["done"], 0)

    def test_no_automatic_acceptance(self):
        for changes in (dict(verified=False), dict(state="VERIFY"), dict(revision=OLD)):
            self.assertEqual(totals(sample(record(CHECK), **changes))["done"], 0)

    def test_open_pr_is_visible(self):
        data = sample(dict(record(dict(CHECK, revision=HEAD)), merge=None), state="VERIFY")
        html = render(data)
        self.assertIn("/pull/81", html)
        self.assertIn("/commit/" + HEAD, html)
        self.assertNotIn("Merge " + MAIN[:7], html)
        self.assertEqual(totals(data)["done"], 0)

    def test_failed_or_pending_check_prevents_acceptance(self):
        for outcome in ("pending", "fail"):
            data = sample(record(CHECK, dict(CHECK, name="smoke", result=outcome)))
            self.assertEqual(totals(data)["done"], 0)

    def test_retry_keeps_history(self):
        data = sample(record(dict(CHECK, result="fail"), CHECK))
        html = render(data)
        self.assertLess(html.index("fallito"), html.index("superato"))
        self.assertEqual(totals(data)["done"], 1)

    def test_deployment_is_not_validation(self):
        data = sample(record(CHECK, DEPLOY, target="PRODUCTION"))
        self.assertIn("Distribuita, da validare", render(data))
        self.assertEqual(totals(data)["done"], 0)

    def test_runtime_acceptance_requires_positive_validation(self):
        for result, expected in (("pass", 1), ("fail", 0)):
            data = sample(record(CHECK, DEPLOY, dict(VALID, result=result), target="STAGING"))
            self.assertEqual(totals(data)["done"], expected)
            self.assertIn("/issues/28#issuecomment-99", render(data))

    def test_rollback_preserves_evidence_but_blocks_progress(self):
        data = sample(record(CHECK, DEPLOY, VALID, BACK, target="PRODUCTION"))
        html = render(data)
        for text in ("Validata", "Ripristino eseguito", "/commit/" + OLD, "/actions/runs/11"):
            self.assertIn(text, html)
        self.assertEqual(totals(data)["done"], 0)

    def test_invalid_sequences(self):
        for events in ((VALID,), (BACK,), (DEPLOY, DEPLOY), (DEPLOY, BACK, VALID),
                       (DEPLOY, dict(BACK, restored=MAIN)), (dict(DEPLOY, revision=HEAD),)):
            with self.assertRaises(ValueError):
                review(28, record(*events, target="PRODUCTION"), MAIN)
        with self.assertRaises(ValueError):
            review(28, record(DEPLOY), MAIN)

    def test_url_and_scope_guards(self):
        for path in ("issues/29", "issues/28?x", "../issues/28", "https://example.invalid", "runs/0"):
            with self.assertRaises(ValueError):
                render(sample(record(dict(CHECK, source=path))))

    def test_bad_metadata(self):
        for change in (dict(head="bad"), dict(pr=True), dict(target="test"), dict(extra=True),
                       dict(events=[dict(CHECK, revision=OLD)]), dict(events=[dict(CHECK, name="<b>")])):
            with self.assertRaises(ValueError):
                review(28, dict(record(CHECK), **change), MAIN)

    def test_dependency_remains_pending_on_failure(self):
        data = sample(record(dict(CHECK, result="fail")))
        data["items"].append(dict(id=30, release="R4", eligible=True, state="TODO",
                                  title="Waiting", depends=[28]))
        self.assertEqual(totals(data)["waiting"][30], [28])
        self.assertTrue(data["items"][0]["verified"])
