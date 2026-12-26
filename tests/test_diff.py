import tempfile
import unittest
from pathlib import Path

from antigravity_protocol.diff import diff_schemas
from antigravity_protocol.schema import Schema

OLD = """syntax = "proto3";
package diff_test;

message User {
optional string name = 1;
optional int32 age = 2;
optional string legacy = 9;
}

enum Role {
ROLE_UNSPECIFIED = 0;
}

service Users {
rpc Get(User) returns (User);
}
"""

NEW = """syntax = "proto3";
package diff_test;

message User {
optional string name = 1;
optional int64 age = 2;
optional string email = 3;
}

message Team {
optional string name = 1;
}

enum Role {
ROLE_UNSPECIFIED = 0;
ROLE_ADMIN = 1;
}

service Users {
rpc Get(User) returns (Team);
rpc Put(Team) returns (Team);
}
"""


class SchemaDiffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.old_dir = self.root / "old"
        self.new_dir = self.root / "new"
        self.old_dir.mkdir()
        self.new_dir.mkdir()
        (self.old_dir / "schema.proto.txt").write_text(OLD, encoding="utf-8")
        (self.new_dir / "schema.proto.txt").write_text(NEW, encoding="utf-8")
        self.old = Schema.load(self.old_dir)
        self.new = Schema.load(self.new_dir)

    def tearDown(self):
        self.temp.cleanup()

    def test_added_and_removed_messages(self):
        report = diff_schemas(self.old, self.new)
        self.assertEqual(report["messages_added"], ["diff_test.Team"])
        self.assertEqual(report["messages_removed"], [])

    def test_changed_fields_are_numbered_and_typed(self):
        report = diff_schemas(self.old, self.new)
        changed = report["messages_changed"]["diff_test.User"]
        self.assertEqual([field["name"] for field in changed["fields_removed"]], ["legacy"])
        self.assertEqual([field["name"] for field in changed["fields_added"]], ["email"])
        self.assertEqual(changed["fields_changed"][0]["before"]["type"], "int32")
        self.assertEqual(changed["fields_changed"][0]["after"]["type"], "int64")

    def test_enum_and_service_changes(self):
        report = diff_schemas(self.old, self.new)
        self.assertEqual(report["enums_changed"]["diff_test.Role"]["values_added"], {"1": "ROLE_ADMIN"})
        service = report["services_changed"]["diff_test.Users"]
        self.assertEqual(service["rpcs_added"][0]["name"], "Put")
        self.assertEqual(service["rpcs_changed"][0]["name"], "Get")

    def test_identical_schemas_have_no_changes(self):
        report = diff_schemas(self.old, self.old)
        self.assertFalse(report["has_changes"])


if __name__ == "__main__":
    unittest.main()
