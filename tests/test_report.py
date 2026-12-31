"""HTML renderer preserves the audit payload and embeds it without HTML injection."""
import json
from pathlib import Path
import re
import unittest

from measurediff import compare
from measurediff.report import render_html


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ReportTests(unittest.TestCase):
    def result(self):
        return compare(EXAMPLES / "before.csv", EXAMPLES / "after.csv",
                       keys=["sample", "metric"], value="value", unit="unit", source="source")

    def test_payload_exact(self):
        result = self.result()
        html = render_html(result)
        data = re.search(r'<script id="report" type="application/json">(.*?)</script>', html)
        self.assertEqual(json.loads(data.group(1)), result)
        self.assertIn("Measurement evidence", html)
        self.assertEqual(html.count("</script>"), 2)
        self.assertNotIn("<script src=", html)
        self.assertEqual(html, render_html(result))

    def test_input_cannot_escape_script(self):
        result = self.result()
        value = '</script><img src=x onerror=alert(1)><!-- & 雪'
        result["records"][0]["key"]["sample"] = value
        result["before"]["file"] = value
        html = render_html(result)
        self.assertNotIn(value, html)
        self.assertNotIn("<img src=", html)
        self.assertEqual(html.count("</script>"), 2)
        data = re.search(r'<script id="report" type="application/json">(.*?)</script>', html)
        self.assertEqual(json.loads(data.group(1)), result)


if __name__ == "__main__":
    unittest.main()
