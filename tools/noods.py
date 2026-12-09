#!/usr/bin/env python3
"""Scarica archivio e palinsesto di Noods Radio in data/noods.json.

Il sito di Noods non permette di leggere i suoi dati da altri siti (niente CORS),
quindi questo script gira su GitHub Actions ogni 3 ore e salva una copia nel repo,
che l'app legge dallo stesso indirizzo. Gli show già visti restano nel file,
così l'archivio cresce nel tempo.
"""
import datetime
import html
import json
import os
import re
import urllib.request

P = "https://panel.noodsradio.com"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "noods.json")
UA = {"User-Agent": "Mozilla/5.0 (personal radio player)"}
MAX_SHOWS = 400


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def text(h):
    if isinstance(h, dict):
        h = h.get("html", "")
    h = h or ""
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</p>\s*", "\n\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(h)).strip()


def iso_date(d):
    m = re.match(r"(\d\d)\.(\d\d)\.(\d\d)$", d or "")
    return f"20{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def main():
    old = []
    try:
        with open(OUT) as f:
            old = json.load(f).get("shows", [])
    except Exception:
        pass
    known = {s["id"]: s for s in old}

    lst = get(P + "/shows.json")
    fresh = []
    seen = set()
    for x in lst.get("latest", []) + lst.get("featured", []):
        sid = x.get("id")
        if not sid or sid in seen:
            continue
        seen.add(sid)
        if sid in known and known[sid].get("desc") is not None:
            fresh.append(known[sid])
            continue
        entry = {
            "id": sid,
            "t": x.get("title", ""),
            "d": iso_date(x.get("date")),
            "img": x.get("artworkMd", ""),
            "sc": x.get("soundcloud", ""),
            "mc": x.get("mixcloud", ""),
            "desc": "",
            "tracks": "",
        }
        try:
            d = get(f"{P}/{sid}.json")
            entry["desc"] = text(d.get("description"))
            entry["tracks"] = text(d.get("tracklist"))
            a = d.get("artisttag")
            if isinstance(a, list):
                a = ", ".join(str(v) for v in a if v)
            entry["artist"] = a or ""
        except Exception as e:
            print("dettagli non letti:", sid, e)
        fresh.append(entry)

    shows = fresh + [s for s in old if s["id"] not in seen]
    shows = [s for s in shows if s.get("sc") or s.get("mc")]
    shows.sort(key=lambda s: s.get("d", ""), reverse=True)  # ordinamento stabile: a parità di data resta l'ordine del sito
    shows = shows[:MAX_SHOWS]

    sched = []
    try:
        sj = get(P + "/shows-schedule.json")
        now = datetime.datetime.now(datetime.timezone.utc)
        keys = set()
        for day in sj.values():
            if not isinstance(day, list):
                continue
            for e in day:
                s, en = e.get("startDateUtc"), e.get("endDateUtc")
                if not s or not en or (s, e.get("title")) in keys:
                    continue
                end = datetime.datetime.fromisoformat(en.replace("Z", "+00:00"))
                if end < now - datetime.timedelta(hours=2):
                    continue
                keys.add((s, e.get("title")))
                sched.append({"t": e.get("title", ""), "s": s, "e": en, "img": e.get("image", "")})
        sched.sort(key=lambda e: e["s"])
    except Exception as e:
        print("palinsesto non letto:", e)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"shows": shows, "schedule": sched}, f, ensure_ascii=False, indent=0)
    print(len(shows), "show,", len(sched), "voci di palinsesto")


if __name__ == "__main__":
    main()
