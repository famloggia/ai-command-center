import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from unittest.mock import Mock

from acc.adapter import Event
from acc.bridge import Bridge, DEMO
from acc.permissions import MarkerPermissions
from acc.relay import exchange


class PermissionTests(unittest.TestCase):
    def setUp(self):
        self.sender = Mock()
        self.other = replace(DEMO, session=replace(DEMO.session, project_id="project_second"))
        self.second = Mock()
        self.policy = MarkerPermissions([(DEMO, self.sender), (self.other, self.second)])
        self.dispatch = Mock(return_value=(Event(DEMO, "finish", False), 0))
        self.emit = Mock()
        self.order = dict(project=DEMO.session.project_id, task=DEMO.task_id,
                          correlation=DEMO.correlation_id, action="run_marker")
        self.receipt = dict(self.order, action="acknowledged")

    def deliver(self, receipt=None):
        replies = iter([self.order, self.receipt if receipt is None else receipt])
        exchange(DEMO, self.sender, self.policy, Mock(), replies.__next__, self.emit,
                 lambda grant: Bridge(grant, self.dispatch))

    def test_explicit_scope_and_sender(self):
        self.assertRaises(ValueError, MarkerPermissions, [(DEMO, self.sender), (DEMO, self.second)])
        self.assertRaises(PermissionError, self.policy.claim, DEMO, self.second)
        for changed in (replace(DEMO, task_id="task_other"), replace(DEMO, issue_id="issue_other"),
                        replace(DEMO, correlation_id="corr_other"),
                        replace(DEMO, session=replace(DEMO.session, agent_id="agent_other"))):
            self.assertRaises(PermissionError, self.policy.claim, changed, self.sender)
        self.deliver()
        self.dispatch.assert_called_once_with(DEMO)

    def test_revoke_only_one_project(self):
        self.policy.revoke(DEMO.session.project_id)
        self.assertRaises(PermissionError, self.deliver)
        self.emit.assert_not_called()
        self.dispatch.assert_not_called()
        self.policy.claim(self.other, self.second)
        self.policy.verify(self.other, self.second)
        self.second.assert_called_once_with()

    def test_revoke_during_binding(self):
        self.sender.side_effect = lambda: self.policy.revoke(DEMO.session.project_id)
        self.assertRaises(PermissionError, self.deliver)
        self.dispatch.assert_not_called()

    def test_revoke_during_execution(self):
        def revoke(grant):
            self.policy.revoke(grant.session.project_id)
            return Event(grant, "finish", False), 0
        self.dispatch.side_effect = revoke
        self.assertRaises(PermissionError, self.deliver)
        self.assertEqual(self.emit.call_count, 1)
        self.dispatch.assert_called_once_with(DEMO)

    def test_duplicate_after_success(self):
        self.deliver()
        self.assertRaises(PermissionError, self.deliver)
        self.dispatch.assert_called_once_with(DEMO)
        self.assertEqual(self.emit.call_count, 2)

    def test_uncertain_receipt_cannot_replay(self):
        self.assertRaises(ValueError, self.deliver, self.order)
        self.assertRaises(PermissionError, self.deliver)
        self.dispatch.assert_called_once_with(DEMO)

    def test_concurrent_claim_is_single_use(self):
        def attempt(_):
            try:
                self.policy.claim(DEMO, self.sender)
                return True
            except PermissionError:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(attempt, range(16))), 1)

    def test_stale_order_after_restart(self):
        fresh = replace(DEMO, task_id="task_fresh", correlation_id="corr_fresh")
        permissions = MarkerPermissions([(fresh, self.sender)])
        with self.assertRaises(ValueError):
            exchange(fresh, self.sender, permissions, Mock(), lambda: self.order, self.emit,
                     lambda grant: Bridge(grant, self.dispatch))
        self.dispatch.assert_not_called()
