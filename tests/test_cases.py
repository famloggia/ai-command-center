import unittest
from unittest.mock import Mock, patch

from acc.cases import colors, isolated, release, request


class CasesTests(unittest.TestCase):
    def setUp(self):
        ticket = patch("acc.cases.secrets.token_hex", return_value="fixture")
        ticket.start()
        self.addCleanup(ticket.stop)

    def test_isolated_release(self):
        ask = Mock(return_value=dict(ticket="fixture", valid="R1", example=" R1", policy="reject"))
        self.assertIn("rejected padding", isolated(release, ask))
        ask.assert_called_once()

    def test_generated_inputs_detect_all_mutations(self):
        ask = Mock(return_value=dict(ticket="fixture", valid="#aaBB11", short="#11111",
                                     long="#1111111", nonhex="#aaGG11"))
        self.assertIn("three distinct", isolated(colors, ask))
        ask.assert_called_once()

    def test_weak_inputs_rejected(self):
        ask = Mock(return_value=dict(ticket="fixture", valid="#aaBB11", short="#1111111",
                                     long="#1111111", nonhex="#aaGG11"))
        self.assertRaises(RuntimeError, isolated, colors, ask)

    def test_unrelated_or_unsafe_response(self):
        for data in [dict(ticket="stale", value="yes"), dict(ticket="fixture", value=True),
                     dict(ticket="fixture", value="yes", command="extra"),
                     dict(ticket="fixture", value="x"*65)]:
            self.assertRaises(RuntimeError, request, Mock(return_value=data), "test", "", ["value"])

    def test_disconnect_cleans_up(self):
        roots = []

        def lost(root, ask):
            roots.append(root)
            raise BrokenPipeError

        self.assertRaises(BrokenPipeError, isolated, lost, None)
        self.assertFalse(roots[0].exists())
