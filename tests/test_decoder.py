import base64
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from antigravity_protocol.cli import main
from antigravity_protocol.detect import detect_message
from antigravity_protocol.schema import Schema, SchemaError
from antigravity_protocol.wire import DecodeError, decode_message

PROTOCOL_DIR = Path(__file__).resolve().parent.parent / "protocol"


class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema.load(PROTOCOL_DIR)

    def test_loads_the_published_schema(self):
        self.assertEqual(len(self.schema.files), 58)
        self.assertGreaterEqual(len(self.schema.messages), 2800)
        self.assertGreaterEqual(len(self.schema.enums), 300)
        self.assertEqual(len(self.schema.services), 16)

    def test_timestamp_fields(self):
        message = self.schema.message("google.protobuf.Timestamp")
        self.assertEqual(message.field_by_number(1).name, "seconds")
        self.assertEqual(message.field_by_number(2).name, "nanos")

    def test_nested_enum_is_scoped_to_parent_message(self):
        enum = self.schema.enum("exa.codeium_common_pb.RemoteControlDetails.Transport")
        self.assertEqual(enum.values[1], "TRANSPORT_WEB_CHANNEL")

    def test_missing_type_is_a_clear_error(self):
        with self.assertRaises(SchemaError):
            self.schema.message("missing.Type")


class WireTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema.load(PROTOCOL_DIR)

    def test_decodes_known_timestamp(self):
        value = decode_message(
            bytes.fromhex("08ac02108001"),
            "google.protobuf.Timestamp",
            self.schema,
        )
        self.assertEqual(value, {"seconds": 300, "nanos": 128})

    def test_decodes_nested_messages(self):
        # CortexRunState.workflow_state.plan_input.goal = "hi"
        payload = bytes.fromhex("0a0612040a026869")
        value = decode_message(payload, "exa.cortex_pb.CortexRunState", self.schema)
        self.assertEqual(value["workflow_state"]["plan_input"]["goal"], "hi")

    def test_decodes_repeated_strings(self):
        payload = bytes.fromhex("2a01612a0162")
        value = decode_message(payload, "exa.cortex_pb.PlanInput", self.schema)
        self.assertEqual(value["next_steps"], ["a", "b"])

    def test_decodes_packed_repeated_uint32(self):
        payload = bytes.fromhex("2203010203")
        value = decode_message(payload, "exa.cortex_pb.CortexStepOutline", self.schema)
        self.assertEqual(value["parent_step_numbers"], [1, 2, 3])

    def test_decodes_enum_name(self):
        payload = bytes.fromhex("1001")
        value = decode_message(
            payload,
            "exa.codeium_common_pb.RemoteControlDetails",
            self.schema,
        )
        self.assertEqual(value["transport"], "TRANSPORT_WEB_CHANNEL")

    def test_preserves_unknown_fields(self):
        payload = bytes.fromhex("08ac02182a")
        value = decode_message(payload, "google.protobuf.Timestamp", self.schema)
        self.assertEqual(value["seconds"], 300)
        self.assertEqual(value["_unknown_fields"][0]["field"], 3)
        self.assertEqual(value["_unknown_fields"][0]["value"], 42)

    def test_bad_length_is_rejected(self):
        with self.assertRaises(DecodeError):
            decode_message(bytes.fromhex("0a0500"), "google.protobuf.Timestamp", self.schema)

    def test_negative_int64_is_signed(self):
        payload = bytes.fromhex("08ffffffffffffffffff01")
        value = decode_message(payload, "google.protobuf.Timestamp", self.schema)
        self.assertEqual(value["seconds"], -1)


class ExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema.load(PROTOCOL_DIR)
        cls.examples = Path(__file__).resolve().parent.parent / "examples"

    def test_timestamp_fixture(self):
        value = decode_message(
            (self.examples / "timestamp.bin").read_bytes(),
            "google.protobuf.Timestamp",
            self.schema,
        )
        self.assertEqual(value, {"seconds": 300, "nanos": 128})

    def test_cascade_config_fixture(self):
        value = decode_message(
            (self.examples / "cascade_config.bin").read_bytes(),
            "exa.cortex_pb.CascadeConfig",
            self.schema,
        )
        self.assertEqual(value["dynamic_workspace_uris"][1], "file:///workspace/src")

    def test_hook_args_fixture(self):
        value = decode_message(
            (self.examples / "hook_args.bin").read_bytes(),
            "exa.hooks_pb.HookArgs",
            self.schema,
        )
        self.assertEqual(value["common"]["conversation_id"], "conv-123")
        self.assertEqual(value["common"]["model_name"], "gemini-3.8-flash")

    def test_framed_fixture(self):
        frame = (self.examples / "grpc_timestamp.frame").read_bytes()
        payload = frame[5:]
        value = decode_message(payload, "google.protobuf.Timestamp", self.schema)
        self.assertEqual(value["seconds"], 300)


class DetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema.load(PROTOCOL_DIR)

    def test_timestamp_is_in_top_candidates(self):
        candidates = detect_message(bytes.fromhex("08ac02108001"), self.schema, limit=5)
        self.assertTrue(candidates)
        names = [candidate.type_name for candidate in candidates]
        self.assertIn("google.protobuf.Timestamp", names)

    def test_empty_input_has_no_candidates(self):
        self.assertEqual(detect_message(b"", self.schema), [])

    def test_malformed_input_has_no_candidates(self):
        self.assertEqual(detect_message(b"\xff\xff", self.schema), [])


class CliTests(unittest.TestCase):
    def run_cli(self, args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(args)
        return code, output.getvalue()

    def test_json_output(self):
        code, output = self.run_cli(
            ["--type", "google.protobuf.Timestamp", "--base64", "CKwCEIAB", "--json"]
        )
        self.assertEqual(code, 0)
        payload = json.loads(output)
        self.assertEqual(payload["type"], "google.protobuf.Timestamp")
        self.assertEqual(payload["value"], {"seconds": 300, "nanos": 128})

    def test_connect_frame_prefix_is_stripped(self):
        message = bytes.fromhex("08ac02108001")
        frame = b"\x00" + len(message).to_bytes(4, "big") + message
        encoded = base64.b64encode(frame).decode("ascii")
        code, output = self.run_cli(
            [
                "--type",
                "google.protobuf.Timestamp",
                "--base64",
                encoded,
                "--framed",
                "--json",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["value"]["seconds"], 300)

    def test_list_filters_types(self):
        code, output = self.run_cli(["--list", "Timestamp"])
        self.assertEqual(code, 0)
        self.assertIn("google.protobuf.Timestamp", output)

    def test_missing_type_is_usage_error(self):
        code, output = self.run_cli(["--base64", "CKwCEIAB"])
        self.assertEqual(code, 2)
        self.assertIn("--type", output)

    def test_auto_detection_lists_timestamp(self):
        code, output = self.run_cli(["--auto", "--base64", "CKwCEIAB"])
        self.assertEqual(code, 0)
        self.assertIn("google.protobuf.Timestamp", output)
        self.assertIn("heuristic", output.lower())
        self.assertIn("ambiguous", output.lower())


if __name__ == "__main__":
    unittest.main()
