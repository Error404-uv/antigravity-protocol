import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


class ExplorerDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((DOCS / "schema.json").read_text(encoding="utf-8"))
        cls.messages = {item["name"]: item for item in cls.data["messages"]}
        cls.enums = {item["name"]: item for item in cls.data["enums"]}

    def test_generated_counts_match_published_schema(self):
        self.assertEqual(self.data["stats"]["files"], 58)
        self.assertEqual(self.data["stats"]["messages"], 2882)
        self.assertEqual(self.data["stats"]["fields"], 9286)
        self.assertEqual(self.data["stats"]["enums"], 356)
        self.assertEqual(self.data["stats"]["services"], 16)

    def test_every_message_has_a_published_source(self):
        protocol_files = {path.name for path in (DOCS / "protocol").iterdir() if path.is_file()}
        for message in self.data["messages"]:
            self.assertIn(message["source"], protocol_files)
            self.assertTrue(message["fields"] is not None)

    def test_nested_types_keep_the_real_package(self):
        enum_def = self.enums["exa.codeium_common_pb.RemoteControlDetails.Transport"]
        self.assertEqual(enum_def["package"], "exa.codeium_common_pb")
        self.assertEqual(enum_def["values"][1]["name"], "TRANSPORT_WEB_CHANNEL")

    def test_enum_and_message_links_have_valid_targets(self):
        for message in self.data["messages"]:
            for field in message["fields"]:
                if field["kind"] == "message":
                    self.assertIn(field["type"], self.messages)
                if field["kind"] == "enum":
                    self.assertIn(field["type"], self.enums)

    def test_services_and_rpcs_are_exported(self):
        services = {service["name"]: service for service in self.data["services"]}
        self.assertEqual(len(services), 16)
        self.assertEqual(sum(len(service["rpcs"]) for service in services.values()), 662)
        analytics = services["exa.analytics_pb.AnalyticsService"]
        self.assertEqual(len(analytics["rpcs"]), 7)
        self.assertEqual(analytics["rpcs"][0]["name"], "RecordCommandUsage")

    def test_explorer_assets_exist(self):
        for name in ("index.html", "styles.css", "app.js", "assets/explorer.png"):
            self.assertGreater((DOCS / name).stat().st_size, 0, name)

    def test_ui_does_not_depend_on_a_backend(self):
        app = (DOCS / "app.js").read_text(encoding="utf-8")
        self.assertIn("./schema.json", app)
        self.assertNotRegex(app, r"https?://(?!localhost)")


if __name__ == "__main__":
    unittest.main()
