#!/usr/bin/env python3
"""Generate accurate self-hosted GitHub Activity, Stats, Streak & Language SVGs."""

from __future__ import annotations

import argparse
import datetime
import html
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"
USER_AGENT = "ridloabelian-stats-generator/1.0"

TZ_COOKIE_MAP = {
    7: "Asia%2FJakarta",
    0: "UTC",
    8: "Asia%2FMakassar",
    9: "Asia%2FJayapura",
}

PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0d1117",
        "bg2": "#0f172a",
        "border": "#2e343b",
        "accent": "#10b981",
        "accent2": "#34d399",
        "amber": "#f59e0b",
        "text": "#f0f6fc",
        "label": "#c9d1d9",
        "muted": "#8b949e",
        "divider": "#21262d",
        "grid": "#1e293b",
    },
    "light": {
        "bg": "#ffffff",
        "bg2": "#f8fafc",
        "border": "#e2e8f0",
        "accent": "#059669",
        "accent2": "#047857",
        "amber": "#d97706",
        "text": "#0f172a",
        "label": "#334155",
        "muted": "#64748b",
        "divider": "#e2e8f0",
        "grid": "#e2e8f0",
    },
}

SANS_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO_FONT = "'JetBrains Mono','Fira Code',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def resolve_token() -> str:
    """Resolve a GitHub token from environment variables or gh CLI."""
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if token:
        return token
    try:
        output = subprocess.check_output(
            ["gh", "auth", "token"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if output:
            return output
    except (OSError, subprocess.CalledProcessError):
        pass
    raise RuntimeError("No GitHub token found via GITHUB_TOKEN, GH_TOKEN, or gh auth token.")


def http_request_with_retry(req: urllib.request.Request, timeout: int = 25) -> str:
    """Execute an HTTP request with retries on transient 429/5xx or network errors."""
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {exc.code} for {req.full_url}: {detail[:300]}") from exc
        except urllib.error.URLError as exc:
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise RuntimeError(f"Network error for {req.full_url}: {exc}") from exc
    raise RuntimeError(f"Exhausted retries for {req.full_url}")


def graphql(token: str, query: str, variables: dict | None = None) -> dict:
    """Execute a GitHub GraphQL query."""
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    body = json.loads(http_request_with_retry(req, timeout=30))
    if body.get("errors"):
        raise RuntimeError(f"GraphQL errors: {body['errors']}")
    return body["data"]


def fetch_profile_and_repos(token: str, username: str) -> dict:
    """Fetch user metadata, all-time PR/issue counts, and all owned public repositories."""
    query = """
    query($login: String!, $cursor: String) {
      user(login: $login) {
        name
        login
        location
        createdAt
        pullRequests { totalCount }
        issues { totalCount }
        allPublicRepos: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, after: $cursor) {
          totalCount
          pageInfo { hasNextPage endCursor }
          nodes {
            name
            isFork
            isArchived
            stargazerCount
            primaryLanguage { name color }
          }
        }
      }
    }
    """
    repos: list[dict] = []
    user_meta: dict | None = None
    cursor: str | None = None
    while True:
        data = graphql(token, query, {"login": username, "cursor": cursor})["user"]
        if not data:
            raise RuntimeError(f"User '{username}' not found via GraphQL.")
        if user_meta is None:
            user_meta = {
                "name": data.get("name") or username,
                "login": data.get("login") or username,
                "location": data.get("location") or "",
                "createdAt": data["createdAt"],
                "pullRequests": int(data["pullRequests"]["totalCount"]),
                "issues": int(data["issues"]["totalCount"]),
                "allPublicRepos": int(data["allPublicRepos"]["totalCount"]),
            }
        conn = data["repositories"]
        repos.extend(conn.get("nodes") or [])
        if not conn["pageInfo"]["hasNextPage"]:
            break
        cursor = conn["pageInfo"]["endCursor"]

    assert user_meta is not None
    user_meta["ownedNonForkPublicRepos"] = repos
    return user_meta


def fetch_yearly_collections(token: str, username: str, start_year: int, end_year: int) -> dict[int, dict]:
    """Fetch all yearly contributionsCollection windows in a single GraphQL request."""
    years = list(range(start_year, end_year + 1))
    aliases = "\n".join(
        f'y{yr}: contributionsCollection(from: "{yr}-01-01T00:00:00Z", to: "{yr}-12-31T23:59:59Z") '
        "{ restrictedContributionsCount totalCommitContributions totalPullRequestContributions "
        "totalIssueContributions totalRepositoryContributions "
        "contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } }"
        for yr in years
    )
    query = f"query($login: String!) {{ user(login: $login) {{ {aliases} }} }}"
    data = graphql(token, query, {"login": username})["user"]

    yearly: dict[int, dict] = {}
    for yr in years:
        cc = data[f"y{yr}"]
        days: dict[datetime.date, int] = {}
        for week in cc["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                dt = datetime.date.fromisoformat(day["date"])
                if dt.year == yr:
                    days[dt] = int(day["contributionCount"])
        yearly[yr] = {
            "total": int(cc["contributionCalendar"]["totalContributions"]),
            "restricted": int(cc["restrictedContributionsCount"]),
            "commits": int(cc["totalCommitContributions"]),
            "prs": int(cc["totalPullRequestContributions"]),
            "issues": int(cc["totalIssueContributions"]),
            "repos": int(cc["totalRepositoryContributions"]),
            "days": days,
        }
    return yearly


def fetch_web_year_calendar(username: str, year: int, tz_offset: int) -> dict[datetime.date, int]:
    """Fetch GitHub's live public contributions grid HTML for one calendar year."""
    url = f"https://github.com/users/{username}/contributions?from={year}-01-01&to={year}-12-31"
    tz_cookie = TZ_COOKIE_MAP.get(tz_offset, "UTC")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; ridloabelian-stats-sync/1.0)",
            "Cookie": f"tz={tz_cookie}",
        },
    )
    html_text = http_request_with_retry(req, timeout=25)

    id_to_date: dict[str, str] = {}
    for cid, date_str in re.findall(
        r'id="(contribution-day-component-\d+-\d+)"[^>]*?data-date="(\d{4}-\d{2}-\d{2})"',
        html_text,
    ):
        id_to_date[cid] = date_str
    if not id_to_date:
        for date_str, cid in re.findall(
            r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*?id="(contribution-day-component-\d+-\d+)"',
            html_text,
        ):
            id_to_date[cid] = date_str

    counts: dict[datetime.date, int] = {}
    for cid, tip in re.findall(
        r'for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]+)</tool-tip>',
        html_text,
    ):
        date_str = id_to_date.get(cid)
        if not date_str:
            continue
        dt = datetime.date.fromisoformat(date_str)
        if dt.year != year:
            continue
        match = re.match(r"(\d+)\s+contribution", tip.strip())
        counts[dt] = int(match.group(1)) if match else 0

    return counts


def format_date(dt: datetime.date, include_year: bool) -> str:
    """Format a date cleanly without platform-specific strftime flags."""
    month = dt.strftime("%b")
    if include_year:
        return f"{month} {dt.day}, {dt.year}"
    return f"{month} {dt.day}"


def format_range(start: datetime.date | None, end: datetime.date | None, ref_year: int) -> str:
    """Format a streak date range concisely."""
    if start is None or end is None:
        return "No active streak"
    if start == end:
        return format_date(start, start.year != ref_year)
    if start.year == ref_year and end.year == ref_year:
        return f"{format_date(start, False)} - {format_date(end, False)}"
    return f"{format_date(start, True)} - {format_date(end, True)}"


def compute_nice_ticks(max_val: int) -> tuple[int, list[int]]:
    """Compute a clean ceiling and 3 Y-axis tick values (0, mid, top)."""
    if max_val <= 10:
        return 10, [0, 5, 10]
    raw_step = max_val / 2.0
    magnitude = 10 ** math.floor(math.log10(raw_step))
    candidates = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]
    step = int(math.ceil(raw_step))
    for mult in candidates:
        cand = int(math.ceil(mult * magnitude))
        if cand * 2 >= max_val * 1.08:
            step = cand
            break
    top = step * 2
    return top, [0, step, top]


def format_compact(value: int) -> str:
    """Format Y-axis tick compactly (e.g. 1.2k, 600)."""
    if value >= 1000:
        if value % 1000 == 0:
            return f"{value // 1000}k"
        return f"{value / 1000:.1f}k"
    return str(value)


def esc(text: object) -> str:
    """XML-escape text for safe SVG embedding."""
    return html.escape(str(text), quote=True)


def truncate_text(text: str, max_chars: int) -> str:
    """Truncate text cleanly with ellipsis if needed."""
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def build_metrics(username: str, token: str, tz_offset: int) -> dict:
    """Collect, cross-verify, and compute all GitHub profile metrics."""
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today = (now_utc + datetime.timedelta(hours=tz_offset)).date()

    profile = fetch_profile_and_repos(token, username)
    created_dt = datetime.datetime.fromisoformat(profile["createdAt"].replace("Z", "+00:00")).date()
    start_year = created_dt.year

    yearly = fetch_yearly_collections(token, username, start_year, today.year)
    gql_all_time = sum(y["total"] for y in yearly.values())
    total_commits = sum(y["commits"] for y in yearly.values())
    total_restricted = sum(y["restricted"] for y in yearly.values())
    total_prs = max(profile["pullRequests"], sum(y["prs"] for y in yearly.values()))

    active_years = sorted(
        yr for yr, info in yearly.items() if info["total"] > 0 or yr in (today.year, today.year - 1)
    )

    daily: dict[datetime.date, int] = {}
    source_by_year: dict[str, str] = {}

    for yr, info in yearly.items():
        if yr not in active_years:
            for dt, cnt in info["days"].items():
                if dt <= today:
                    daily[dt] = cnt
            continue

        gql_yr_total = info["total"]
        tolerance = max(10, int(gql_yr_total * 0.05))
        chosen_days: dict[datetime.date, int] | None = None
        try:
            web_days = fetch_web_year_calendar(username, yr, tz_offset)
            if len(web_days) >= 300 and abs(sum(web_days.values()) - gql_yr_total) <= tolerance:
                chosen_days = web_days
                source_by_year[str(yr)] = "web_html"
            else:
                source_by_year[str(yr)] = f"graphql_fallback(web_days={len(web_days)},web_sum={sum(web_days.values())},gql={gql_yr_total})"
        except Exception as exc:  # noqa: BLE001
            source_by_year[str(yr)] = f"graphql_fallback(error={type(exc).__name__})"

        src_days = chosen_days if chosen_days is not None else info["days"]
        for dt, cnt in src_days.items():
            if dt <= today:
                daily[dt] = cnt

    all_time_total = sum(daily.values())
    active_dates = sorted(dt for dt, cnt in daily.items() if cnt > 0)
    active_days_all_time = len(active_dates)

    # Longest streak across all dates <= today
    longest_streak = 0
    longest_start: datetime.date | None = None
    longest_end: datetime.date | None = None
    run = 0
    run_start: datetime.date | None = None
    prev_dt: datetime.date | None = None
    for dt in active_dates:
        if prev_dt is not None and (dt - prev_dt).days == 1:
            run += 1
        else:
            run = 1
            run_start = dt
        if run >= longest_streak:
            longest_streak = run
            longest_start = run_start
            longest_end = dt
        prev_dt = dt

    # Current streak (ending today if active today, else yesterday)
    ptr = today if daily.get(today, 0) > 0 else today - datetime.timedelta(days=1)
    current_streak = 0
    current_end: datetime.date | None = ptr if daily.get(ptr, 0) > 0 else None
    current_start: datetime.date | None = None
    while daily.get(ptr, 0) > 0:
        current_streak += 1
        current_start = ptr
        ptr -= datetime.timedelta(days=1)

    # Global sanity checks to prevent publishing corrupted data
    public_repos = profile["allPublicRepos"]
    if all_time_total <= 0 or public_repos <= 0:
        raise RuntimeError(f"Sanity check failed: all_time_total={all_time_total}, public_repos={public_repos}")
    global_tol = max(20, int(gql_all_time * 0.05))
    if abs(all_time_total - gql_all_time) > global_tol:
        raise RuntimeError(
            f"Sanity check failed: web/hybrid all_time_total={all_time_total} diverges from GraphQL={gql_all_time}"
        )
    if not (0 <= current_streak <= longest_streak <= active_days_all_time):
        raise RuntimeError(
            f"Sanity check failed: current={current_streak}, longest={longest_streak}, active={active_days_all_time}"
        )

    cutoff_12m = today - datetime.timedelta(days=364)
    last_year_total = sum(cnt for dt, cnt in daily.items() if cutoff_12m <= dt <= today)
    active_days_12m = sum(1 for dt, cnt in daily.items() if cutoff_12m <= dt <= today and cnt > 0)

    months: list[tuple[int, int]] = []
    yr_ptr, mo_ptr = today.year, today.month
    for _ in range(12):
        months.append((yr_ptr, mo_ptr))
        mo_ptr -= 1
        if mo_ptr == 0:
            mo_ptr = 12
            yr_ptr -= 1
    months.reverse()
    monthly_series = [
        (
            f"{y % 100:02d}/{m:02d}",
            sum(cnt for dt, cnt in daily.items() if dt.year == y and dt.month == m),
        )
        for y, m in months
    ]

    owned_repos = profile["ownedNonForkPublicRepos"]
    total_stars = sum(int(r.get("stargazerCount") or 0) for r in owned_repos)

    lang_counts: Counter[str] = Counter()
    lang_colors: dict[str, str] = {}
    for repo in owned_repos:
        if repo.get("isFork") or repo.get("isArchived"):
            continue
        pl = repo.get("primaryLanguage")
        if not pl or not pl.get("name"):
            continue
        name = pl["name"]
        lang_counts[name] += 1
        lang_colors[name] = pl.get("color") or "#8b949e"

    tagged_repos = sum(lang_counts.values())
    top_langs = [
        {"name": name, "count": count, "color": lang_colors[name]}
        for name, count in lang_counts.most_common(6)
    ]
    remainder = tagged_repos - sum(item["count"] for item in top_langs)
    if remainder > 0:
        top_langs.append({"name": "Other", "count": remainder, "color": "#8b949e"})

    first_date = active_dates[0] if active_dates else created_dt
    years_ago = max(1, (today - created_dt).days // 365)

    return {
        "username": profile["login"],
        "display_name": profile["name"],
        "location": profile["location"] or "Bandung, Indonesia",
        "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "today_local": today.isoformat(),
        "tz_offset_hours": tz_offset,
        "years_ago": years_ago,
        "first_date": first_date.isoformat(),
        "total_range": f"{format_date(first_date, True)} - Present",
        "all_time_total": all_time_total,
        "gql_all_time": gql_all_time,
        "last_year_total": last_year_total,
        "active_days_12m": active_days_12m,
        "public_repos": public_repos,
        "total_stars": total_stars,
        "total_commits": total_commits,
        "total_restricted": total_restricted,
        "total_prs": total_prs,
        "current_streak": current_streak,
        "current_range": format_range(current_start, current_end, today.year),
        "longest_streak": longest_streak,
        "longest_range": format_range(longest_start, longest_end, today.year),
        "monthly_series": monthly_series,
        "tagged_repos": tagged_repos,
        "languages": top_langs,
        "sources_by_year": source_by_year,
    }


def render_profile_details_svg(m: dict, theme: str) -> str:
    """Render 540x180 Profile Details + 12-Month Contribution Area Chart SVG."""
    p = PALETTES[theme]
    gid = f"pd_{theme}"
    title_name = esc(m["username"])
    subtitle = esc(f"({m['display_name']})")
    loc = esc(truncate_text(m["location"], 24))

    rows = [
        (
            "M8 1.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM7.25 4.25a.75.75 0 0 1 1.5 0v3.34l2.22 1.28a.75.75 0 1 1-.75 1.3l-2.6-1.5a.75.75 0 0 1-.37-.65V4.25Z",
            f"{m['all_time_total']:,} Contributions on GitHub",
        ),
        (
            "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8Z",
            f"{m['public_repos']} Public Repos",
        ),
        (
            "M4.75 0a.75.75 0 0 1 .75.75V2h5V.75a.75.75 0 0 1 1.5 0V2h1.25c.966 0 1.75.784 1.75 1.75v10.5A1.75 1.75 0 0 1 13.25 16H2.75A1.75 1.75 0 0 1 1 14.25V3.75C1 2.784 1.784 2 2.75 2H4V.75A.75.75 0 0 1 4.75 0ZM2.5 7.5v6.75c0 .138.112.25.25.25h10.5a.25.25 0 0 0 .25-.25V7.5Z",
            f"Joined GitHub {m['years_ago']} years ago",
        ),
        (
            "M8 0a6 6 0 0 1 6 6c0 3.74-4.18 8.05-5.44 9.28a.8.8 0 0 1-1.12 0C6.18 14.05 2 9.74 2 6a6 6 0 0 1 6-6Zm0 3.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z",
            loc,
        ),
    ]

    info_svg = []
    for idx, (path_d, label) in enumerate(rows):
        y = 66 + idx * 24
        info_svg.append(
            f'<g transform="translate(20, {y - 11})">'
            f'<svg width="14" height="14" viewBox="0 0 16 16" fill="{p["accent"]}">'
            f'<path d="{path_d}"/></svg></g>'
            f'<text x="41" y="{y}" fill="{p["label"]}" font-family="{SANS_FONT}" font-size="11.5" font-weight="500">{esc(label)}</text>'
        )

    # 12-month area chart
    series: list[tuple[str, int]] = m["monthly_series"]
    max_cnt = max((cnt for _, cnt in series), default=0)
    top_tick, ticks = compute_nice_ticks(max_cnt)

    plot_x0, plot_x1 = 282.0, 518.0
    plot_y0, plot_y1 = 48.0, 148.0
    plot_w = plot_x1 - plot_x0
    plot_h = plot_y1 - plot_y0

    grid_svg = []
    for tick in ticks:
        ty = plot_y1 - (tick / top_tick) * plot_h
        grid_svg.append(
            f'<line x1="{plot_x0:.1f}" y1="{ty:.1f}" x2="{plot_x1:.1f}" y2="{ty:.1f}" '
            f'stroke="{p["grid"]}" stroke-width="1" stroke-dasharray="3 3"/>'
            f'<text x="{plot_x0 - 6:.1f}" y="{ty + 3.5:.1f}" text-anchor="end" '
            f'fill="{p["muted"]}" font-family="{MONO_FONT}" font-size="9.5">{esc(format_compact(tick))}</text>'
        )

    points: list[tuple[float, float, str, int]] = []
    n = max(1, len(series) - 1)
    for i, (lbl, cnt) in enumerate(series):
        px = plot_x0 + (i / n) * plot_w
        py = plot_y1 - (cnt / top_tick) * plot_h
        points.append((px, py, lbl, cnt))

    poly_pts = " ".join(f"{px:.1f},{py:.1f}" for px, py, _, _ in points)
    area_d = (
        f"M {points[0][0]:.1f},{plot_y1:.1f} "
        + " ".join(f"L {px:.1f},{py:.1f}" for px, py, _, _ in points)
        + f" L {points[-1][0]:.1f},{plot_y1:.1f} Z"
    )

    x_labels = []
    for i, (px, _, lbl, _) in enumerate(points):
        if i % 2 == 1:
            x_labels.append(
                f'<text x="{px:.1f}" y="164" text-anchor="middle" fill="{p["muted"]}" '
                f'font-family="{MONO_FONT}" font-size="9">{esc(lbl)}</text>'
            )

    peak_idx = max(range(len(points)), key=lambda i: points[i][3])
    last_px, last_py, _, _ = points[-1]
    peak_px, peak_py, _, _ = points[peak_idx]
    dots_svg = [
        f'<circle cx="{peak_px:.1f}" cy="{peak_py:.1f}" r="3.2" fill="{p["amber"]}" stroke="{p["bg"]}" stroke-width="1.5"/>'
        if peak_idx != len(points) - 1
        else "",
        f'<circle cx="{last_px:.1f}" cy="{last_py:.1f}" r="3.5" fill="{p["accent2"]}" stroke="{p["bg"]}" stroke-width="1.5"/>',
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 180" width="540" height="180" role="img" aria-label="GitHub Profile Details for {title_name}">
  <defs>
    <linearGradient id="{gid}_top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p['accent']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{p['amber']}" stop-opacity="0.9"/>
    </linearGradient>
    <linearGradient id="{gid}_area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{p['accent']}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{p['accent']}" stop-opacity="0.02"/>
    </linearGradient>
    <clipPath id="{gid}_clip">
      <rect x="0.75" y="0.75" width="538.5" height="178.5" rx="8"/>
    </clipPath>
  </defs>
  <g clip-path="url(#{gid}_clip)">
    <rect x="0.75" y="0.75" width="538.5" height="178.5" fill="{p['bg']}"/>
    <rect x="0" y="0" width="540" height="2.5" fill="url(#{gid}_top)"/>
    <text x="20" y="34" fill="{p['text']}" font-family="{SANS_FONT}" font-size="15.5" font-weight="700">{title_name} <tspan fill="{p['muted']}" font-size="11.5" font-weight="500">{subtitle}</tspan></text>
    <line x1="240" y1="18" x2="240" y2="162" stroke="{p['divider']}" stroke-width="1"/>
    {''.join(info_svg)}
    <text x="518" y="32" text-anchor="end" fill="{p['accent2']}" font-family="{SANS_FONT}" font-size="11.5" font-weight="600">{m['last_year_total']:,} contributions (12m)</text>
    {''.join(grid_svg)}
    <path d="{area_d}" fill="url(#{gid}_area)"/>
    <polyline points="{poly_pts}" fill="none" stroke="{p['accent']}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>
    {''.join(dots_svg)}
    {''.join(x_labels)}
  </g>
  <rect x="0.75" y="0.75" width="538.5" height="178.5" rx="8" fill="none" stroke="{p['border']}" stroke-width="1.2"/>
</svg>"""


def render_stats_svg(m: dict, theme: str) -> str:
    """Render 320x180 GitHub Stats card SVG."""
    p = PALETTES[theme]
    gid = f"st_{theme}"
    rows = [
        (
            "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z",
            "Total Stars",
            f"{m['total_stars']:,}",
            p["amber"],
        ),
        (
            "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
            "Public Commits",
            f"{m['total_commits']:,}",
            p["accent"],
        ),
        (
            "M4 4a4 4 0 0 1 8 0v2h.25c.966 0 1.75.784 1.75 1.75v5.5A1.75 1.75 0 0 1 12.25 15h-8.5A1.75 1.75 0 0 1 2 13.25v-5.5C2 6.784 2.784 6 3.75 6H4Zm8.25 3.5h-8.5a.25.25 0 0 0-.25.25v5.5c0 .138.112.25.25.25h8.5a.25.25 0 0 0 .25-.25v-5.5a.25.25 0 0 0-.25-.25ZM10.5 6V4a2.5 2.5 0 1 0-5 0v2Z",
            "Private Contribs",
            f"{m['total_restricted']:,}",
            p["accent2"],
        ),
        (
            "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
            "Pull Requests",
            f"{m['total_prs']:,}",
            p["accent"],
        ),
        (
            "M9.504 1.132a.75.75 0 0 1 .37.98l-2.01 4.638h3.886a.75.75 0 0 1 .56 1.248l-6.5 7.25a.75.75 0 0 1-1.26-.77L6.39 9.75H2.75a.75.75 0 0 1-.576-1.23l6.35-7.618a.75.75 0 0 1 .98-.27Z",
            "Active Days (12m)",
            f"{m['active_days_12m']:,}",
            p["amber"],
        ),
    ]

    row_svg = []
    for idx, (path_d, label, val, icon_color) in enumerate(rows):
        y = 60 + idx * 24
        row_svg.append(
            f'<g transform="translate(20, {y - 11})">'
            f'<svg width="14" height="14" viewBox="0 0 16 16" fill="{icon_color}">'
            f'<path d="{path_d}"/></svg></g>'
            f'<text x="41" y="{y}" fill="{p["label"]}" font-family="{SANS_FONT}" font-size="12" font-weight="500">{esc(label)}</text>'
            f'<text x="300" y="{y}" text-anchor="end" fill="{p["text"]}" font-family="{MONO_FONT}" font-size="12.5" font-weight="700">{esc(val)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180" width="320" height="180" role="img" aria-label="GitHub Stats for {esc(m['username'])}">
  <defs>
    <linearGradient id="{gid}_top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p['accent']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{p['amber']}" stop-opacity="0.9"/>
    </linearGradient>
    <clipPath id="{gid}_clip">
      <rect x="0.75" y="0.75" width="318.5" height="178.5" rx="8"/>
    </clipPath>
  </defs>
  <g clip-path="url(#{gid}_clip)">
    <rect x="0.75" y="0.75" width="318.5" height="178.5" fill="{p['bg']}"/>
    <rect x="0" y="0" width="320" height="2.5" fill="url(#{gid}_top)"/>
    <text x="20" y="33" fill="{p['text']}" font-family="{SANS_FONT}" font-size="15.5" font-weight="700">GitHub Stats</text>
    <text x="300" y="32" text-anchor="end" fill="{p['muted']}" font-family="{MONO_FONT}" font-size="9.5" letter-spacing="0.8">LIVE · SYNC</text>
    <line x1="20" y1="42" x2="300" y2="42" stroke="{p['divider']}" stroke-width="1"/>
    {''.join(row_svg)}
  </g>
  <rect x="0.75" y="0.75" width="318.5" height="178.5" rx="8" fill="none" stroke="{p['border']}" stroke-width="1.2"/>
</svg>"""


def render_streak_svg(m: dict, theme: str) -> str:
    """Render 495x195 GitHub Streak card SVG matching emerald dark/light palette."""
    p = PALETTES[theme]
    gid = f"sk_{theme}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 195" width="495" height="195" role="img" aria-label="GitHub Contribution Streak for {esc(m['username'])}">
  <defs>
    <linearGradient id="{gid}_top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p['accent']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{p['amber']}" stop-opacity="0.9"/>
    </linearGradient>
    <mask id="{gid}_ring_mask">
      <rect x="0" y="0" width="495" height="195" fill="#ffffff"/>
      <circle cx="247.5" cy="48" r="11" fill="#000000"/>
    </mask>
    <clipPath id="{gid}_clip">
      <rect x="0.75" y="0.75" width="493.5" height="193.5" rx="8"/>
    </clipPath>
  </defs>
  <g clip-path="url(#{gid}_clip)">
    <rect x="0.75" y="0.75" width="493.5" height="193.5" fill="{p['bg']}"/>
    <rect x="0" y="0" width="495" height="2.5" fill="url(#{gid}_top)"/>
    <line x1="165" y1="30" x2="165" y2="165" stroke="{p['divider']}" stroke-width="1"/>
    <line x1="330" y1="30" x2="330" y2="165" stroke="{p['divider']}" stroke-width="1"/>

    <!-- Total Contributions -->
    <text x="82.5" y="90" text-anchor="middle" fill="{p['text']}" font-family="{SANS_FONT}" font-size="28" font-weight="700">{m['all_time_total']:,}</text>
    <text x="82.5" y="122" text-anchor="middle" fill="{p['label']}" font-family="{SANS_FONT}" font-size="12.5" font-weight="600">Total Contributions</text>
    <text x="82.5" y="146" text-anchor="middle" fill="{p['muted']}" font-family="{SANS_FONT}" font-size="11">{esc(m['total_range'])}</text>

    <!-- Current Streak -->
    <circle cx="247.5" cy="86" r="38" fill="none" stroke="{p['accent']}" stroke-width="5" mask="url(#{gid}_ring_mask)"/>
    <g transform="translate(237.5, 36)">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="{p['accent2']}">
        <path d="M13.5.67s.74 2.65.74 4.8c0 2.06-1.35 3.73-3.41 3.73-2.07 0-3.63-1.67-3.63-3.73l.03-.36C5.21 7.51 4 10.62 4 14c0 4.42 3.58 8 8 8s8-3.58 8-8C20 8.61 17.41 3.8 13.5.67zM11.71 19c-1.78 0-3.22-1.4-3.22-3.14 0-1.62 1.05-2.76 2.81-3.12 1.77-.36 3.6-1.21 4.62-2.58.39 1.29.59 2.65.59 4.04 0 2.65-2.15 4.8-4.8 4.8z"/>
      </svg>
    </g>
    <text x="247.5" y="96" text-anchor="middle" fill="{p['text']}" font-family="{SANS_FONT}" font-size="28" font-weight="700">{m['current_streak']:,}</text>
    <text x="247.5" y="147" text-anchor="middle" fill="{p['accent']}" font-family="{SANS_FONT}" font-size="13" font-weight="700">Current Streak</text>
    <text x="247.5" y="167" text-anchor="middle" fill="{p['muted']}" font-family="{SANS_FONT}" font-size="11">{esc(m['current_range'])}</text>

    <!-- Longest Streak -->
    <text x="412.5" y="90" text-anchor="middle" fill="{p['text']}" font-family="{SANS_FONT}" font-size="28" font-weight="700">{m['longest_streak']:,}</text>
    <text x="412.5" y="122" text-anchor="middle" fill="{p['label']}" font-family="{SANS_FONT}" font-size="12.5" font-weight="600">Longest Streak</text>
    <text x="412.5" y="146" text-anchor="middle" fill="{p['muted']}" font-family="{SANS_FONT}" font-size="11">{esc(m['longest_range'])}</text>
  </g>
  <rect x="0.75" y="0.75" width="493.5" height="193.5" rx="8" fill="none" stroke="{p['border']}" stroke-width="1.2"/>
</svg>"""


def render_langs_svg(m: dict, theme: str) -> str:
    """Render 365x195 Top Languages by Repo Donut Chart SVG."""
    p = PALETTES[theme]
    gid = f"lg_{theme}"
    langs = m["languages"]
    total = max(1, m["tagged_repos"])

    cx, cy, r = 82.0, 115.0, 42.0
    circ = 2.0 * math.pi * r
    arcs_svg = []
    offset = 0.0
    for idx, item in enumerate(langs):
        count = item["count"]
        if idx == len(langs) - 1:
            seg_len = max(0.0, circ - offset)
        else:
            seg_len = circ * (count / total)
        arcs_svg.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{esc(item["color"])}" '
            f'stroke-width="16" stroke-dasharray="{seg_len:.3f} {circ:.3f}" '
            f'stroke-dashoffset="{-offset:.3f}" transform="rotate(-90 {cx} {cy})"/>'
        )
        offset += seg_len

    legend_svg = []
    start_y = 63
    step_y = 19
    for idx, item in enumerate(langs[:7]):
        ly = start_y + idx * step_y
        pct = 100.0 * item["count"] / total
        stat_str = f"{item['count']} ({pct:.0f}%)"
        legend_svg.append(
            f'<circle cx="164" cy="{ly - 4}" r="4.5" fill="{esc(item["color"])}"/>'
            f'<text x="175" y="{ly}" fill="{p["label"]}" font-family="{SANS_FONT}" font-size="11.5" font-weight="500">{esc(truncate_text(item["name"], 14))}</text>'
            f'<text x="345" y="{ly}" text-anchor="end" fill="{p["muted"]}" font-family="{MONO_FONT}" font-size="10.5">{esc(stat_str)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 365 195" width="365" height="195" role="img" aria-label="Top Languages by Repo for {esc(m['username'])}">
  <defs>
    <linearGradient id="{gid}_top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p['accent']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{p['amber']}" stop-opacity="0.9"/>
    </linearGradient>
    <clipPath id="{gid}_clip">
      <rect x="0.75" y="0.75" width="363.5" height="193.5" rx="8"/>
    </clipPath>
  </defs>
  <g clip-path="url(#{gid}_clip)">
    <rect x="0.75" y="0.75" width="363.5" height="193.5" fill="{p['bg']}"/>
    <rect x="0" y="0" width="365" height="2.5" fill="url(#{gid}_top)"/>
    <text x="20" y="33" fill="{p['text']}" font-family="{SANS_FONT}" font-size="15.5" font-weight="700">Top Languages by Repo</text>
    <text x="345" y="32" text-anchor="end" fill="{p['muted']}" font-family="{MONO_FONT}" font-size="10">{m['tagged_repos']} repos</text>
    <line x1="20" y1="42" x2="345" y2="42" stroke="{p['divider']}" stroke-width="1"/>
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{p['grid']}" stroke-width="16"/>
    {''.join(arcs_svg)}
    <text x="{cx}" y="{cy + 2}" text-anchor="middle" fill="{p['text']}" font-family="{SANS_FONT}" font-size="18" font-weight="700">{m['tagged_repos']}</text>
    <text x="{cx}" y="{cy + 16}" text-anchor="middle" fill="{p['muted']}" font-family="{SANS_FONT}" font-size="10">repos</text>
    {''.join(legend_svg)}
  </g>
  <rect x="0.75" y="0.75" width="363.5" height="193.5" rx="8" fill="none" stroke="{p['border']}" stroke-width="1.2"/>
</svg>"""


def write_outputs(metrics: dict, out_dir: Path) -> None:
    """Validate XML for all 8 SVGs and write SVGs + stats-meta.json to out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    renderers = {
        "profile-details": render_profile_details_svg,
        "stats": render_stats_svg,
        "streak": render_streak_svg,
        "langs": render_langs_svg,
    }
    for card_name, fn in renderers.items():
        for theme in ("dark", "light"):
            svg_text = fn(metrics, theme)
            ET.fromstring(svg_text)
            (out_dir / f"{card_name}-{theme}.svg").write_text(svg_text, encoding="utf-8")

    (out_dir / "stats-meta.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate self-hosted GitHub profile activity & streak SVGs.")
    parser.add_argument("--user", default="ridloabelian", help="GitHub username (default: ridloabelian)")
    parser.add_argument("--out-dir", required=True, help="Output directory for generated SVGs and metadata")
    parser.add_argument("--tz-offset", type=int, default=7, help="UTC offset hours for local date (default: 7 for WIB)")
    args = parser.parse_args()

    token = resolve_token()
    metrics = build_metrics(args.user, token, args.tz_offset)
    write_outputs(metrics, Path(args.out_dir))

    print(
        f"Generated 8 SVGs + stats-meta.json in {args.out_dir}: "
        f"all_time={metrics['all_time_total']}, last_12m={metrics['last_year_total']}, "
        f"public_repos={metrics['public_repos']}, stars={metrics['total_stars']}, "
        f"current_streak={metrics['current_streak']} ({metrics['current_range']}), "
        f"longest_streak={metrics['longest_streak']} ({metrics['longest_range']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
