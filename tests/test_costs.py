import copy
import subprocess
import sys
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from acc.costs import CostDenied, included
from acc.subscription import Endpoint
from scripts.check_costs import report


class CostTests(unittest.TestCase):
    def setUp(self):
        self.account = dict(account=dict(type="chatgpt", planType="plus"))
        self.limits = dict(planType="plus", limitId="codex", spendControlReached=False,
                           credits=dict(hasCredits=False, unlimited=False, balance="0.00"))
        self.usage = dict(ordinaryUsageAllowed=True, rateLimits=self.limits)

    def test_explicit_included_only(self):
        included(self.account, self.usage)
        for auth in ("apiKey", "unknown", None):
            with self.assertRaises(CostDenied):
                included(dict(account=dict(type=auth)), self.usage)
        for plan in ("pro", None, "free"):
            with self.assertRaises(CostDenied):
                included(dict(account=dict(type="chatgpt", planType=plan)), self.usage)

    def test_windows_and_resets_never_grant_permission(self):
        self.limits["primary"] = dict(usedPercent=0, resetsAt=1)
        for allowed in (None, False, 1, "true"):
            with self.assertRaises(CostDenied):
                included(self.account, dict(self.usage, ordinaryUsageAllowed=allowed))
        for used in (100, 101, -1, True, "0", None):
            self.limits["secondary"] = dict(usedPercent=used)
            with self.assertRaises(CostDenied):
                included(self.account, self.usage)

    def test_spend_unknown_or_reached(self):
        for flag in (None, True, 0, "", []):
            self.limits["spendControlReached"] = flag
            with self.assertRaises(CostDenied):
                included(self.account, self.usage)
        del self.limits["spendControlReached"]
        with self.assertRaises(CostDenied):
            included(self.account, self.usage)

    def test_codex_bucket_must_agree_on_permission(self):
        bucket = copy.deepcopy(self.limits)
        self.usage["rateLimitsByLimitId"] = {"codex": bucket}
        included(self.account, self.usage)
        for change in (dict(planType="pro"), dict(spendControlReached=True),
                       dict(rateLimitReachedType="limit"), dict(individualLimit={}),
                       dict(limitId="other"), dict(credits=None)):
            self.usage["rateLimitsByLimitId"] = {"codex": dict(bucket, **change)}
            with self.assertRaises(CostDenied):
                included(self.account, self.usage)
        for invalid in ({}, [], {"other": bucket}):
            with self.assertRaises(CostDenied):
                included(self.account, dict(self.usage, rateLimitsByLimitId=invalid))

    def test_no_paid_fallback_or_payload_override(self):
        self.usage["allowPaid"] = True
        for change in (dict(hasCredits=True), dict(unlimited=True), dict(hasCredits=0),
                       dict(balance="0.01"), dict(balance=False), dict(balance="unknown")):
            usage = copy.deepcopy(self.usage)
            usage["rateLimits"]["credits"].update(change)
            with self.assertRaises(CostDenied):
                included(self.account, usage)

    def test_refuse_before_thread_creation(self):
        client = Endpoint(Mock(), Mock())
        client.rpc = Mock(side_effect=[{}, self.account, dict(self.usage, ordinaryUsageAllowed=None)])
        with self.assertRaises(CostDenied):
            client.open()
        self.assertEqual([c.args[0] for c in client.rpc.call_args_list],
                         ["initialize", "account/read", "account/rateLimits/read"])

    def test_recheck_before_dispatch_and_after_completion(self):
        client = Endpoint(Mock(), Mock())
        client.thread = "fixture"
        client.rpc = Mock(side_effect=[self.account, self.usage, dict(turn=dict(id="one")),
                                      self.account, dict(self.usage, ordinaryUsageAllowed=False)])
        client.next_event = Mock(side_effect=[
            dict(method="item/completed", params=dict(threadId="fixture", turnId="one",
                 item=dict(type="agentMessage", text="{}"))),
            dict(method="turn/completed", params=dict(threadId="fixture",
                 turn=dict(id="one", status="completed")))])
        with self.assertRaises(CostDenied):
            client.ask("synthetic")
        with self.assertRaises(RuntimeError):
            client.ask("retry")
        self.assertEqual([c.args[0] for c in client.rpc.call_args_list].count("turn/start"), 1)

    def test_second_turn_cannot_reuse_first_authorization(self):
        client = Endpoint(Mock(), Mock())
        client.thread = "fixture"
        client.calls = 1
        self.limits["credits"]["hasCredits"] = True
        client.rpc = Mock(side_effect=[self.account, self.usage])
        with self.assertRaises(CostDenied):
            client.ask("synthetic")
        self.assertEqual([c.args[0] for c in client.rpc.call_args_list],
                         ["account/read", "account/rateLimits/read"])

    def test_no_receipts_does_not_imply_free_or_zero(self):
        with patch("scripts.check_costs.journal", side_effect=FileNotFoundError), \
                patch("scripts.check_costs.bound", return_value=nullcontext()):
            self.assertEqual(report(), dict(token_usage=None, included_usage="confirmed_at_check",
                                            paid_execution="disabled", charges="unavailable",
                                            remaining_quota="unavailable"))

    def test_receipts_cannot_authorize_or_disclose_errors(self):
        with patch("scripts.check_costs.journal", return_value=nullcontext()), \
                patch("scripts.check_costs.summary", return_value={"receipts": 42}), \
                patch("scripts.check_costs.bound", side_effect=RuntimeError("private")):
            result = report()
        self.assertEqual(result["token_usage"], {"receipts": 42})
        self.assertEqual(result["included_usage"], "unconfirmed")
        self.assertNotIn("private", str(result))
        self.assertIn("stop", result)

    def test_no_paid_switch(self):
        result = subprocess.run([sys.executable, "-m", "scripts.check_costs", "--allow-paid"],
                                capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"accepts no options", result.stderr)
