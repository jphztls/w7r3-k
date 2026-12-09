#!/usr/bin/env python3
"""Scarica l'indice dell'archivio di LYL Radio in data/lyl.json.

Le API di LYL non permettono di cercare negli episodi, quindi questo script
gira su GitHub Actions una volta al giorno e salva titolo, artisti, data,
descrizione, tracklist e audio di tutti gli episodi. L'app cerca in questo file.
"""
import json
import os
import urllib.request

API = "https://strapi.lyl.live/graphql"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "lyl.json")
UA = {"User-Agent": "Mozilla/5.0 (personal radio player)", "Content-Type": "application/json"}
Q = """query($l:Int!,$s:Int){ episodes(pagination:{limit:$l,start:$s}, sort:["startAt:desc"]) {
  title artists startAt mixcloud soundcloud audio { url } description tracks image { url formats } } }"""
PAGE = 200


def page(start):
    body = json.dumps({"query": Q, "variables": {"l": PAGE, "s": start}}).encode()
    req = urllib.request.Request(API, data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.load(r)
    if j.get("errors"):
        raise RuntimeError(j["errors"])
    return j["data"]["episodes"] or []


def main():
    out, start = [], 0
    while True:
        L = page(start)
        for e in L:
            au = (e.get("audio") or {}).get("url") or ""
            mc, sc = e.get("mixcloud") or "", e.get("soundcloud") or ""
            if not (au or mc or sc):
                continue
            img = e.get("image") or {}
            f = img.get("formats") or {}
            small = (f.get("medium") or f.get("small") or {}).get("url") or img.get("url") or ""
            row = {"t": (e.get("title") or "").strip(), "a": e.get("artists") or "", "d": (e.get("startAt") or "")[:10],
                   "img": small, "desc": e.get("description") or "", "tr": e.get("tracks") or ""}
            if au:
                row["au"] = au
            elif mc:
                row["mc"] = mc
            else:
                row["sc"] = sc
            out.append(row)
        if len(L) < PAGE:
            break
        start += PAGE
    if len(out) < 50:
        raise SystemExit("troppo pochi episodi, non sovrascrivo")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        json.dump({"episodes": out}, fh, ensure_ascii=False, separators=(",", ":"))
    print(len(out), "episodi")


if __name__ == "__main__":
    main()
