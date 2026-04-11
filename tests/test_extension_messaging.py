import importlib
import sys
import types
import unittest


# Provide lightweight stubs so tests can run even when optional runtime deps
# are not installed in the local environment.
if "fastapi" not in sys.modules:
    fastapi_stub = types.ModuleType("fastapi")

    class _FastAPI:
        pass

    fastapi_stub.FastAPI = _FastAPI
    sys.modules["fastapi"] = fastapi_stub

if "iris" not in sys.modules:
    iris_stub = types.ModuleType("iris")

    class _Runtime:
        pass

    class _PySystemMessage:
        pass

    iris_stub.Runtime = _Runtime
    iris_stub.PySystemMessage = _PySystemMessage
    iris_stub.jit = types.SimpleNamespace(set_jit_logging=lambda *args, **kwargs: None)
    iris_stub.offload = lambda **kwargs: (lambda fn: fn)
    sys.modules["iris"] = iris_stub

ext_module = importlib.import_module("fastapi_iris.extension")
FastAPIIris = ext_module.FastAPIIris


class FakeRuntime:
    def __init__(self):
        self.sent = []
        self.sent_many = []
        self.resolve_map = {}

    def send(self, pid, data):
        self.sent.append((pid, data))
        return True

    def send_many(self, pid, payloads):
        payload_list = list(payloads)
        self.sent_many.append((pid, payload_list))
        return len(payload_list)

    def send_named(self, name, data):
        self.sent.append((name, data))
        return True

    def resolve(self, name):
        return self.resolve_map.get(name)

    def mailbox_backpressure(self, pid):
        return "HIGH"

    def send_with_backpressure(self, pid, data):
        self.sent.append((pid, data))
        return True, "NORMAL"

    def send_user_with_backpressure(self, pid, data):
        self.sent.append((pid, data))
        return True, "CRITICAL"


class FastAPIIrisMessagingTests(unittest.TestCase):
    def setUp(self):
        self.ext = FastAPIIris()
        self.ext.rt = FakeRuntime()

    def test_prepare_payload_handles_bytes_like(self):
        self.assertEqual(self.ext._prepare_payload(b"abc"), b"abc")
        self.assertEqual(self.ext._prepare_payload(bytearray(b"abc")), b"abc")
        self.assertEqual(self.ext._prepare_payload(memoryview(b"abc")), b"abc")

    def test_send_many_serializes_each_payload(self):
        accepted = self.ext.send_many(
            42,
            [
                {"event": "a"},
                b"raw",
                memoryview(b"mv"),
            ],
        )
        self.assertEqual(accepted, 3)
        self.assertEqual(len(self.ext.rt.sent_many), 1)
        pid, payloads = self.ext.rt.sent_many[0]
        self.assertEqual(pid, 42)
        self.assertEqual(payloads[1], b"raw")
        self.assertEqual(payloads[2], b"mv")
        self.assertIsInstance(payloads[0], bytes)

    def test_send_named_many_resolves_name_and_batches(self):
        self.ext.rt.resolve_map["logger"] = 7
        accepted = self.ext.send_named_many("logger", [{"i": 1}, {"i": 2}])
        self.assertEqual(accepted, 2)
        self.assertEqual(self.ext.rt.sent_many[0][0], 7)

    def test_send_named_many_returns_zero_when_unresolved(self):
        accepted = self.ext.send_named_many("missing", [{"i": 1}])
        self.assertEqual(accepted, 0)
        self.assertEqual(self.ext.rt.sent_many, [])

    def test_backpressure_wrappers(self):
        self.assertEqual(self.ext.mailbox_backpressure(10), "HIGH")

        ok, level = self.ext.send_with_backpressure(10, {"x": 1})
        self.assertTrue(ok)
        self.assertEqual(level, "NORMAL")

        ok2, level2 = self.ext.send_user_with_backpressure(10, {"y": 2})
        self.assertTrue(ok2)
        self.assertEqual(level2, "CRITICAL")


if __name__ == "__main__":
    unittest.main()
