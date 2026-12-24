#!/usr/bin/env python3
"""Read-only report of public GitHub pull requests, not an achievement counter."""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://api.github.com/search/issues"
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
PAGE_SIZE = 100
PAGE_LIMIT = 10  # GitHub Search API exposes at most 1000 matches.


def parse_login(value):
    if not LOGIN.fullmatch(value) or "--" in value:
        raise argparse.ArgumentTypeError("invalid GitHub login")
    return value


def parse_date(value):
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("invalid date format")
        return dt.date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD") from exc


def fetch_page(query, page, token=None, opener=urlopen):
    params = urlencode({"q": query, "per_page": PAGE_SIZE, "page": page,
                        "sort": "created", "order": "desc"})
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "github-public-contribution-report/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(API + "?" + params, headers=headers)
    try:
        with opener(req, timeout=20) as response:
            data = json.load(response)
    except HTTPError as exc:
        # Never print response/request headers or tokens.
        if exc.code in (403, 429):
            raise RuntimeError(f"GitHub API access or rate limit (HTTP {exc.code}); retry later or use a read-only token.") from None
        raise RuntimeError(f"GitHub API returned HTTP {exc.code}.") from None
    except (URLError, OSError, ValueError):
        raise RuntimeError("GitHub API request failed; check connectivity or response format.") from None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise RuntimeError("Unexpected GitHub API response.")
    return data


def summarize(login, since=None, *, token=None, fetch=fetch_page):
    """Collect public PRs, deduplicate across moving search pages, report incomplete results."""
    query = f"author:{parse_login(login)} is:pr is:public"
    if since:
        query += f" created:>={parse_date(since)}"
    rows, seen = [], set()
    incomplete = False
    total = 0
    for page in range(1, PAGE_LIMIT + 1):
        result = fetch(query, page, token)
        total = max(total, result.get("total_count", 0))
        incomplete |= bool(result.get("incomplete_results"))
        items = result["items"]
        for item in items:
            pr = item.get("pull_request")
            url = item.get("html_url")
            if not isinstance(pr, dict) or not isinstance(url, str):
                incomplete = True
                continue
            if url in seen:
                incomplete = True
                continue
            # The GitHub search result's repository_url belongs to a REST path.
            repo = item.get("repository_url", "").removeprefix("https://api.github.com/repos/")
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
                incomplete = True
                continue
            seen.add(url)
            state = "merged" if pr.get("merged_at") else ("open" if item.get("state") == "open" else "closed")
            rows.append({"repository": repo, "number": item.get("number"),
                         "title": item.get("title", ""), "state": state,
                         "ownership": "own" if repo.split("/")[0].casefold() == login.casefold() else "external",
                         "url": url, "created_at": item.get("created_at"),
                         "merged_at": pr.get("merged_at")})
        if len(items) < PAGE_SIZE or len(seen) >= total:
            break
    if len(rows) < total or total > PAGE_SIZE * PAGE_LIMIT:
        incomplete = True
    counts = {key: sum(row["state"] == key for row in rows) for key in ("open", "merged", "closed")}
    return {"login": login, "since": since, "search_total": total, "retrieved": len(rows),
            "incomplete": incomplete, "counts": counts, "pull_requests": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("login", type=parse_login, help="GitHub username")
    parser.add_argument("--since", type=parse_date, help="PR creation date, YYYY-MM-DD")
    parser.add_argument("--format", choices=("text", "json", "csv"), default="text")
    args = parser.parse_args(argv)
    try:
        result = summarize(args.login, args.since, token=os.environ.get("GITHUB_TOKEN"))
    except (RuntimeError, argparse.ArgumentTypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    if args.format == "json":
        print(json.dumps(result, indent=2))
    elif args.format == "csv":
        fields = ("repository", "number", "title", "state", "ownership", "url", "created_at", "merged_at")
        writer = csv.DictWriter(sys.stdout, fields)
        writer.writeheader()
        # Titles may be attacker-controlled; neutralize spreadsheet formulas.
        for row in result["pull_requests"]:
            safe = dict(row)
            if safe["title"].startswith(("\t", "\r", "\n")) or safe["title"].lstrip().startswith(("=", "+", "-", "@")):
                safe["title"] = "'" + safe["title"]
            writer.writerow(safe)
    else:
        print(f"{result['login']}: {result['retrieved']} public PRs retrieved")
        print("  " + " | ".join(f"{k}: {v}" for k, v in result["counts"].items()))
        for row in result["pull_requests"]:
            print(f"  [{row['state']}; {row['ownership']}] {row['repository']} #{row['number']} — {row['title']}")
            print(f"    {row['url']}")
        print("Search results are public PR records, not GitHub achievement eligibility.")
    if result["incomplete"]:
        print("Warning: GitHub Search returned incomplete or capped results.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
