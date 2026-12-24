# GitHub public contribution report

A dependency-free Python CLI for tracking public pull requests across repositories, including whether a PR is open, merged or closed without merge. Useful when maintaining your portfolio or following upstream contributions.

```bash
python contribution_report.py Arbaz-hai --since 2026-12-01
python contribution_report.py Arbaz-hai --format json > contributions.json
python contribution_report.py Arbaz-hai --format csv > contributions.csv
python -m unittest -v
```

Requires Python 3.9+. Uses GitHub's read-only [Search REST API](https://docs.github.com/en/rest/search/search#search-issues-and-pull-requests). Public search works without authentication; optionally supply `GITHUB_TOKEN` through your environment to use a higher rate limit. It never stores that token, performs repository writes or requests private PRs. The search API limits results to 1,000 items; a date filter can narrow the window. Exit status 2 means the report is incomplete (for example, the search is capped or returns duplicate/incomplete data); status 1 means the request failed. An external repository means one whose owner differs from the requested username.

The report does **not** calculate or promise GitHub achievements, issue third-party contributor credentials, or auto-create PRs. It reflects searchable public records only. Badge issuance is controlled by GitHub and participating organizations.

For support, open an issue in this repository. Tests simulate the GitHub API, including pagination, merge classification, partial results and rate limits.

AI-assisted implementation and tests using OpenAI Codex.
