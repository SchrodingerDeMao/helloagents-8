from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from plan_tree_tokens import parse_trace_id, split_trace_tokens
from validate_package import _parse_ha_req_list


class TestPlanTreeTokens(unittest.TestCase):
    def test_split_trace_tokens_ignores_placeholders(self) -> None:
        self.assertEqual(split_trace_tokens(""), [])
        self.assertEqual(split_trace_tokens("[?]"), [])
        self.assertEqual(split_trace_tokens("TBD"), [])
        self.assertEqual(split_trace_tokens(" A | B , C "), ["A", "B", "C"])

    def test_parse_trace_id_primary_and_extras(self) -> None:
        req_by_num = {1: "REQ-001", 2: "REQ-002"}
        (
            req_ids,
            unknown_req,
            anchors,
            primary_req,
            extra_reqs,
            primary_anchor,
            extra_anchors,
        ) = parse_trace_id("SC-1|REQ-002|REQ-001|SC-2", req_by_num=req_by_num)
        self.assertEqual(req_ids, ["REQ-002", "REQ-001"])
        self.assertEqual(unknown_req, [])
        self.assertEqual(anchors, ["SC-1", "SC-2"])
        self.assertEqual(primary_req, "REQ-002")
        self.assertEqual(extra_reqs, ["REQ-001"])
        self.assertEqual(primary_anchor, "SC-1")
        self.assertEqual(extra_anchors, ["SC-2"])

    def test_parse_trace_id_unknown_req_token(self) -> None:
        req_by_num = {1: "REQ-001"}
        req_ids, unknown_req, anchors, *_rest = parse_trace_id("REQ-999|SC-A", req_by_num=req_by_num)
        self.assertEqual(req_ids, [])
        self.assertEqual(unknown_req, ["REQ-999"])
        self.assertEqual(anchors, ["SC-A"])

    def test_parse_ha_req_list(self) -> None:
        text = "\n".join(
            [
                "# title",
                "<!-- HA_REQ_LIST:BEGIN -->",
                "- REQ-001: 业务目标",
                "- REQ-002: 成功指标",
                "<!-- HA_REQ_LIST:END -->",
            ]
        )
        items, skip, warnings = _parse_ha_req_list(text)
        self.assertEqual(skip, "")
        self.assertEqual(warnings, [])
        self.assertEqual(items, [(1, "REQ-001"), (2, "REQ-002")])

    def test_plan_tree_template_has_runtime_bootstrap(self) -> None:
        template = (
            SCRIPTS_DIR.parent / "helloagents-templates" / "outputs-plan-tree-mindmap-template.html"
        ).read_text(encoding="utf-8")
        required = [
            'id="ha-plan-tree-data"',
            "bindControls();",
            "rerender();",
            "</script>",
            "</body>",
            "</html>",
        ]
        missing = [item for item in required if item not in template]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
