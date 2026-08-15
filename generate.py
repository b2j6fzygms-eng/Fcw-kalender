import asyncio
import hashlib
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dateutil import parser as dateparser
from playwright.async_api import async_playwright

TEAM = os.getenv("TEAM_NAME", "FC Winterswijk 1")
SOURCE_URL = os.getenv("SOURCE_URL", "").strip()
OUT = Path(os.getenv("OUTPUT_FILE", "docs/fc-winterswijk-1.ics"))
TZ = ZoneInfo("Europe/Amsterdam")

HOME_KEYS = {"hometeam", "home_team", "thuisteam", "home", "teamhome", "homeTeamName"}
AWAY_KEYS = {"awayteam", "away_team", "uitteam", "away", "teamaway", "awayTeamName"}
DATE_KEYS = {"date", "matchdate", "wedstrijdDatum", "startdate", "startDate", "datum", "kickoff", "start"}
TIME_KEYS = {"time", "matchtime", "wedstrijdTijd", "starttime", "startTime", "tijd"}
LOCATION_KEYS = {"location", "venue", "accommodation", "accommodatie", "sportpark"}
ID_KEYS = {"id", "matchid", "wedstrijdId", "gameId"}


def esc(s: str) -> str:
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def folded(s: str):
    # RFC5545 line folding at roughly 73 chars (safe for ASCII-heavy content).
    if len(s) <= 73:
        return s
    parts = [s[:73]]
    s = s[73:]
    while s:
        parts.append(" " + s[:72])
        s = s[72:]
    return "\r\n".join(parts)


def normalize_key(k):
    return re.sub(r"[^a-z0-9]", "", str(k).lower())


def first_value(d, keys):
    nmap = {normalize_key(k): v for k, v in d.items()}
    for k in keys:
        nk = normalize_key(k)
        if nk in nmap and nmap[nk] not in (None, ""):
            return nmap[nk]
    return None


def parse_datetime(date_value, time_value=None):
    if date_value is None:
        return None
    raw = str(date_value).strip()
    if time_value and str(time_value).strip() not in raw:
        raw += " " + str(time_value).strip()
    # ISO first
    try:
        dt = dateparser.parse(raw, dayfirst=True)
        if dt:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=TZ)
            else:
                dt = dt.astimezone(TZ)
            return dt
    except Exception:
        return None
    return None


def candidate_from_dict(d):
    if not isinstance(d, dict):
        return None
    home = first_value(d, HOME_KEYS)
    away = first_value(d, AWAY_KEYS)
    if not home or not away:
        return None
    home, away = str(home).strip(), str(away).strip()
    if TEAM.lower() not in home.lower() and TEAM.lower() not in away.lower() and "fc winterswijk" not in (home + " " + away).lower():
        return None
    dv = first_value(d, DATE_KEYS)
    tv = first_value(d, TIME_KEYS)
    dt = parse_datetime(dv, tv)
    if not dt:
        return None
    loc = first_value(d, LOCATION_KEYS)
    mid = first_value(d, ID_KEYS)
    return {"home": home, "away": away, "start": dt, "location": str(loc or "").strip(), "id": str(mid or "").strip()}


def walk_json(obj, out):
    if isinstance(obj, dict):
        c = candidate_from_dict(obj)
        if c:
            out.append(c)
        for v in obj.values():
            walk_json(v, out)
    elif isinstance(obj, list):
        for v in obj:
            walk_json(v, out)


def fallback_from_text(text):
    """Best-effort parser for visible fixture rows.
    It looks for lines containing FC Winterswijk plus a date/time near the same row/block.
    """
    lines = [re.sub(r"\s+", " ", x).strip() for x in text.splitlines() if x.strip()]
    out = []
    date_rx = re.compile(r"\b(\d{1,2}[-/.]\d{1,2}(?:[-/.]\d{2,4})?|\d{1,2}\s+(?:jan(?:uari)?|feb(?:ruari)?|mrt|maart|apr(?:il)?|mei|jun(?:i)?|jul(?:i)?|aug(?:ustus)?|sep(?:tember)?|okt(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?)\b", re.I)
    time_rx = re.compile(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b")
    for i, line in enumerate(lines):
        if "fc winterswijk" not in line.lower():
            continue
        block = " | ".join(lines[max(0, i-3): min(len(lines), i+4)])
        dm = date_rx.search(block)
        tm = time_rx.search(block)
        if not dm or not tm:
            continue
        date_s = dm.group(1)
        time_s = tm.group(0).replace(".", ":")
        year = datetime.now(TZ).year
        if not re.search(r"\b20\d{2}\b", date_s):
            date_s += f" {year}"
        dt = parse_datetime(date_s, time_s)
        if not dt:
            continue
        # Extract plausible team-v-team construction from the block.
        m = re.search(r"([A-Za-z0-9À-ÿ' .&/-]{2,45})\s+(?:-|–|—|tegen)\s+([A-Za-z0-9À-ÿ' .&/-]{2,45})", block, re.I)
        if m:
            home, away = m.group(1).strip(" |"), m.group(2).strip(" |")
        else:
            # Store the containing line when page structure is unknown.
            home, away = TEAM, re.sub(r"\bprogramma\b", "", line, flags=re.I).strip()[:80]
            if away.lower() == TEAM.lower():
                continue
        out.append({"home": home, "away": away, "start": dt, "location": "", "id": ""})
    return out


def dedupe(matches):
    seen = set(); result = []
    for m in sorted(matches, key=lambda x: x["start"]):
        key = (m["home"].lower(), m["away"].lower(), m["start"].isoformat())
        if key in seen:
            continue
        seen.add(key); result.append(m)
    return result


def make_ics(matches):
    now = datetime.now(TZ).astimezone(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//FCW Calendar//NL//EN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:FC Winterswijk 1",
        "X-WR-TIMEZONE:Europe/Amsterdam", "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
        "X-PUBLISHED-TTL:PT12H",
    ]
    for m in matches:
        start = m["start"].astimezone(TZ)
        end = start + timedelta(hours=2)
        base = m["id"] or f'{m["home"]}|{m["away"]}|{start.isoformat()}'
        uid = hashlib.sha256(base.encode("utf-8")).hexdigest()[:24] + "@fcw-calendar"
        title = f'{m["home"]} - {m["away"]}'
        lines += [
            "BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{now}",
            f"DTSTART;TZID=Europe/Amsterdam:{start.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND;TZID=Europe/Amsterdam:{end.strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:{esc(title)}",
            f"DESCRIPTION:{esc('Automatisch bijgewerkt vanaf ' + SOURCE_URL)}",
        ]
        if m["location"]:
            lines.append(f"LOCATION:{esc(m['location'])}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(folded(x) for x in lines) + "\r\n"


async def main():
    if not SOURCE_URL:
        raise SystemExit("SOURCE_URL ontbreekt. Zet de openbare Voetbal.nl-programma-URL in de GitHub Actions variable SOURCE_URL.")
    json_payloads = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(locale="nl-NL", timezone_id="Europe/Amsterdam")
        async def on_response(resp):
            ctype = (resp.headers.get("content-type") or "").lower()
            if "json" not in ctype:
                return
            try:
                data = await resp.json()
                json_payloads.append(data)
            except Exception:
                pass
        page.on("response", on_response)
        await page.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=60000)
        try:
            await page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass
        await page.wait_for_timeout(3000)
        text = await page.locator("body").inner_text()
        await browser.close()

    matches = []
    for payload in json_payloads:
        walk_json(payload, matches)
    if not matches:
        matches = fallback_from_text(text)
    matches = dedupe(matches)
    if not matches:
        Path("debug-page.txt").write_text(text, encoding="utf-8")
        raise SystemExit("Geen wedstrijden gevonden; bestaande agenda wordt niet overschreven. Zie debug-page.txt in de workflow-artifacts/logs.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(make_ics(matches), encoding="utf-8")
    print(f"{len(matches)} wedstrijden geschreven naar {OUT}")

if __name__ == "__main__":
    asyncio.run(main())
