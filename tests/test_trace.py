import json
import tempfile
import unittest
from pathlib import Path

from antigravity_protocol.schema import Schema
from antigravity_protocol.trace import load_trace

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL_DIR = ROOT / "protocol"
TRACE_DIR = ROOT / "examples" / "trace"


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema.load(PROTOCOL_DIR)

    def test_manifest_trace_decodes_all_steps(self):
        trace = load_trace(TRACE_DIR, self.schema)
        self.assertEqual(trace["name"], "read-file-end-to-end")
        self.assertEqual(len(trace["steps"]), 3)
        self.assertEqual(trace["steps"][0]["phase"], "before_tool")
        self.assertEqual(trace["steps"][0]["value"]["pre_tool_hook_args"]["tool_call"]["name"], "read_file")
        self.assertEqual(trace["steps"][1]["value"]["result"], "export const demo = true;\n")
        self.assertEqual(trace["steps"][2]["value"]["json_args"], '{"path":"src/main.ts"}')

    def test_trace_rejects_missing_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(OSError):
                load_trace(Path(directory), self.schema)

    def test_trace_manifest_is_json(self):
        manifest = json.loads((TRACE_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["steps"]), 3)


if __name__ == "__main__":
    unittest.main()
