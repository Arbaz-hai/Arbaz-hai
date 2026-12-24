import argparse
import contextlib
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import contribution_report as report


def item(number, state, *, owner="alice", merged=False):
    return {"number": number, "title": "Fix", "state": state,
            "repository_url": f"https://api.github.com/repos/{owner}/project",
            "html_url": f"https://github.com/{owner}/project/pull/{number}",
            "created_at": "2026-12-24T00:00:00Z",
            "pull_request": {"merged_at": "2026-12-24T01:00:00Z" if merged else None}}


class ReportTests(unittest.TestCase):
    def test_counts_own_external_and_unmerged(self):
        rows = [item(1, "closed", merged=True), item(2, "open", owner="upstream"), item(3, "closed")]
        result = report.summarize("Alice", fetch=lambda *_: {"total_count": 3, "items": rows})
        self.assertEqual(result["counts"], {"merged": 1, "open": 1, "closed": 1})
        self.assertEqual([r["ownership"] for r in result["pull_requests"]], ["own", "external", "own"])
        self.assertFalse(result["incomplete"])

    def test_query_and_pagination(self):
        calls = []
        def fetch(query, page, token):
            calls.append((query, page, token))
            rows = [item(i, "open") for i in range(1, 101)] if page == 1 else [item(101, "closed")]
            return {"total_count": 101, "items": rows}
        result = report.summarize("alice", "2026-12-01", token="test-token", fetch=fetch)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], ("author:alice is:pr is:public created:>=2026-12-01", 1, "test-token"))
        self.assertEqual(result["retrieved"], 101)
        self.assertFalse(result["incomplete"])

    def test_duplicate_or_incomplete_results(self):
        row = item(1, "open")
        result = report.summarize("alice", fetch=lambda *_: {"total_count": 2, "items":[row, row], "incomplete_results": True})
        self.assertEqual(result["retrieved"], 1)
        self.assertTrue(result["incomplete"])

    def test_search_cap(self):
        result = report.summarize("alice", fetch=lambda _, page, __: {"total_count": 1001, "items": [item((page-1)*100+i, "open") for i in range(1, 101)]})
        self.assertEqual(result["retrieved"], 1000)
        self.assertTrue(result["incomplete"])

    def test_zero_results(self):
        result = report.summarize("alice", fetch=lambda *_: {"total_count": 0, "items":[]})
        self.assertEqual(result["retrieved"], 0)
        self.assertFalse(result["incomplete"])

    def test_public_query_and_header(self):
        def opener(request, timeout):
            self.assertEqual(urlsplit(request.full_url).hostname, "api.github.com")
            self.assertEqual(parse_qs(urlsplit(request.full_url).query)["q"], ["author:alice is:pr is:public"])
            self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
            self.assertEqual(timeout, 20)
            return io.BytesIO(json.dumps({"total_count":0, "items":[]}).encode())
        self.assertEqual(report.fetch_page("author:alice is:pr is:public", 1, "test-token", opener)["total_count"], 0)

    def test_api_rate_limit(self):
        def opener(*args, **kwargs):
            raise HTTPError(report.API, 429, "rate limit", {}, None)
        with self.assertRaisesRegex(RuntimeError, "429"):
            report.fetch_page("test", 1, opener=opener)

    def test_invalid_arguments(self):
        for login in ("alice is:private", "a/b", "-alice", "a--b"):
            with self.assertRaises(argparse.ArgumentTypeError):
                report.parse_login(login)
        with self.assertRaises(argparse.ArgumentTypeError):
            report.parse_date("yesterday")

    def test_csv_formula_neutralization(self):
        row = item(1, "open")
        row["title"] = "=SUM(1,2)"
        result = report.summarize("alice", fetch=lambda *_: {"total_count":1, "items":[row]})
        output = io.StringIO()
        with patch("contribution_report.summarize", return_value=result), contextlib.redirect_stdout(output):
            self.assertEqual(report.main(["alice","--format","csv"]), 0)
        self.assertIn("'=SUM(1,2)", output.getvalue())

if __name__ == "__main__":
    unittest.main()
