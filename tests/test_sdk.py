import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SDK = ROOT / "sdk"


class GeneratedSdkTests(unittest.TestCase):
    def test_typescript_sdk_contains_core_messages(self):
        text = (SDK / "typescript" / "antigravity.d.ts").read_text(encoding="utf-8")
        self.assertIn("export interface A_exa_cortex_pb_CascadeConfig", text)
        self.assertIn('"dynamic_workspace_uris"?: string[];', text)
        self.assertIn("export interface A_google_protobuf_Duration", text)

    def test_python_sdk_imports_and_has_fields(self):
        path = SDK / "python" / "antigravity_types.py"
        spec = importlib.util.spec_from_file_location("generated_antigravity_types", path)
        module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader)
        spec.loader.exec_module(module)
        timestamp = module.A_google_protobuf_Timestamp
        self.assertEqual(set(timestamp.__annotations__), {"seconds", "nanos"})

    def test_generated_counts_are_stable(self):
        python_text = (SDK / "python" / "antigravity_types.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(python_text.count(" = TypedDict("), 2800)
        self.assertGreaterEqual(python_text.count(" = Literal["), 300)

    def test_generated_files_use_lf(self):
        for relative in (
            "typescript/antigravity.d.ts",
            "python/antigravity_types.py",
            "python/__init__.py",
        ):
            self.assertNotIn(b"\r\n", (SDK / relative).read_bytes(), relative)


if __name__ == "__main__":
    unittest.main()
