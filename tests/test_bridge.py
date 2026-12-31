import io
import json
import unittest
from dataclasses import replace
from unittest.mock import Mock

from acc.adapter import Event
from acc.bridge import Bridge, DEMO, VERSION, arguments, serve


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.dispatch = Mock(return_value=(Event(DEMO, "finish", False), 0))
        self.bridge = Bridge(DEMO, self.dispatch)
        self.call = dict(jsonrpc="2.0", id=3, method="tools/call",
                         params=dict(name="acc_probe", arguments=arguments(DEMO)))

    def connect(self):
        init = self.bridge.request(dict(jsonrpc="2.0", id=1, method="initialize",
                                        params=dict(protocolVersion=VERSION)))
        self.assertEqual(init["result"]["protocolVersion"], VERSION)
        self.assertIsNone(self.bridge.request(dict(jsonrpc="2.0", method="notifications/initialized")))

    def test_requires_initialization_and_request_id(self):
        self.assertIn("error", self.bridge.request(self.call))
        self.connect()
        del self.call["id"]
        self.assertIsNone(self.bridge.request(self.call))
        self.dispatch.assert_not_called()

    def test_single_delivery_and_correlation(self):
        self.connect()
        listed = self.bridge.request(dict(jsonrpc="2.0", id=2, method="tools/list"))
        self.assertEqual(listed["result"]["tools"][0]["name"], "acc_probe")
        response = self.bridge.request(self.call)
        self.assertEqual(response["id"], 3)
        self.assertEqual(json.loads(response["result"]["content"][0]["text"]),
                         dict(arguments(DEMO), phase="finish", exitCode=0))
        self.assertTrue(self.bridge.request(self.call)["result"]["isError"])
        self.dispatch.assert_called_once_with(DEMO)

    def test_no_scope_override_or_command_input(self):
        self.connect()
        for key in list(arguments(DEMO)) + ["command", "message"]:
            self.call["params"]["arguments"] = dict(arguments(DEMO), **{key: "private"})
            reply = self.bridge.request(self.call)
            self.assertTrue(reply["result"]["isError"])
            self.assertNotIn("private", str(reply))
        self.dispatch.assert_not_called()

    def test_disconnect_consumes_grant(self):
        self.connect()
        self.dispatch.side_effect = BrokenPipeError("private")
        reply = self.bridge.request(self.call)
        self.assertTrue(reply["result"]["isError"])
        self.assertNotIn("private", str(reply))
        self.assertTrue(self.bridge.request(self.call)["result"]["isError"])
        self.dispatch.assert_called_once()

    def test_unknown_outcome_or_wrong_identity(self):
        other = replace(DEMO, correlation_id="corr_other")
        for event, code in [(Event(other, "finish", False), 0), (Event(DEMO, "finish", True), 0),
                            (Event(DEMO, "finish", False), 1), (Event(DEMO, "fail", False), 1)]:
            self.bridge = Bridge(DEMO, self.dispatch)
            self.connect()
            self.dispatch.return_value = (event, code)
            self.assertTrue(self.bridge.request(self.call)["result"]["isError"])

    def test_duplicate_keys_and_frame_limits(self):
        sink = io.StringIO()
        serve(io.BytesIO(b'{"id":1,"id":2}\n'), sink)
        self.assertEqual(json.loads(sink.getvalue())["error"]["code"], -32700)
        self.assertRaises(ValueError, serve, io.BytesIO(b"x"*16385), sink)
