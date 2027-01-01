"""Private disposable ledgers. Child processes only contend for a SQLite row."""
import multiprocessing
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from acc.journal import journal
from scripts import pilot_consent as consent

HEAD = "a" * 40
DECISION = f"rehearse {HEAD} Aurora Beacon one-developer two-turns-each included-only no-retry"


def claim(home, barrier, owner_scope):
    with patch.object(consent, "journal", lambda: journal(home)):
        if barrier is not None:
            barrier.wait(timeout=15)
        try:
            if owner_scope:
                with journal(home) as history:
                    consent.claim_live(history, HEAD, consent.live_reason(HEAD))
            else:
                consent.consume(HEAD, DECISION)
        except PermissionError:
            os._exit(23)
        # Simulate an abrupt exit immediately after the commit and before dispatch.
        os._exit(0)


class ConsentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        ledger = patch.object(consent, "journal", lambda: journal(self.home))
        ledger.start()
        self.addCleanup(ledger.stop)

    def start_claims(self, count, owner_scope=False):
        context = multiprocessing.get_context("spawn")
        barrier = context.Barrier(count) if count > 1 else None
        children = [context.Process(target=claim, args=(self.home, barrier, owner_scope)) for _ in range(count)]
        try:
            for child in children:
                child.start()
            for child in children:
                child.join(20)
                self.assertFalse(child.is_alive())
            return sorted(child.exitcode for child in children)
        finally:
            for child in children:
                if child.is_alive():
                    child.terminate()
                    child.join()
                child.close()

    def test_restart_after_abrupt_exit(self):
        consent.register(HEAD, DECISION)
        self.assertEqual(self.start_claims(1), [0])
        self.assertEqual(self.start_claims(1), [23])

    def test_two_processes_one_winner(self):
        consent.register(HEAD, DECISION)
        self.assertEqual(self.start_claims(2), [0, 23])
        self.assertRaises(PermissionError, consent.consume, HEAD, DECISION)

    def test_no_implicit_grant_or_reset(self):
        self.assertRaises(PermissionError, consent.consume, HEAD, DECISION)
        consent.register(HEAD, DECISION)
        self.assertRaises(PermissionError, consent.register, HEAD, DECISION)
        consent.consume(HEAD, DECISION)
        self.assertRaises(PermissionError, consent.register, HEAD, DECISION)
        self.assertRaises(PermissionError, consent.consume, HEAD, DECISION)

    def test_exact_scope_and_revision(self):
        consent.register(HEAD, DECISION)
        for wrong in ("", None, True, DECISION.replace("Aurora", "Beacon"),
                      DECISION.replace("two-turns", "three-turns"), DECISION + " retry"):
            self.assertRaises(PermissionError, consent.consume, HEAD, wrong)
        self.assertRaises(PermissionError, consent.consume, "b" * 40, DECISION)
        self.assertRaises(PermissionError, consent.register, "bad", DECISION)
        consent.consume(HEAD, DECISION)

    def test_only_digest_and_state_persist(self):
        consent.register(HEAD, DECISION)
        consent.consume(HEAD, DECISION)
        with journal(self.home, readonly=True) as history:
            rows = history.db.execute("SELECT * FROM pilot_consent_v1").fetchall()
            self.assertEqual(len(rows), 1)
            key, spent = rows[0]
            self.assertEqual((type(key), len(key), spent), (bytes, 32, 1))
            self.assertNotIn(HEAD.encode(), key)
            self.assertEqual(history.db.execute("SELECT count(*) FROM markers").fetchone(), (0,))

    def test_unavailable_private_storage_stops(self):
        consent.register(HEAD, DECISION)
        directory, = self.home.iterdir()
        directory.chmod(0o755)
        self.assertRaises(PermissionError, consent.consume, HEAD, DECISION)
        directory.chmod(0o700)
        consent.consume(HEAD, DECISION)

    def test_failed_write_does_not_report_success(self):
        consent.register(HEAD, DECISION)
        with journal(self.home) as history:
            history.db.execute("""CREATE TRIGGER reject_test BEFORE UPDATE ON pilot_consent_v1
                BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
        self.assertRaises(RuntimeError, consent.consume, HEAD, DECISION)
        with journal(self.home, readonly=True) as history:
            self.assertEqual(history.db.execute("SELECT spent FROM pilot_consent_v1").fetchone(), (0,))

    def test_owner_scope_race_and_restart_leave_rehearsal_unused(self):
        consent.register(HEAD, DECISION)
        self.assertEqual(self.start_claims(2, owner_scope=True), [0, 23])
        self.assertEqual(self.start_claims(1, owner_scope=True), [23])
        consent.consume(HEAD, DECISION)
