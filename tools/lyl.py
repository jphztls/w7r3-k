#!/usr/bin/env python3
"""Scarica l'indice dell'archivio di LYL Radio in data/lyl.json.

Le API di LYL non permettono di cercare negli episodi, quindi questo script
gira su GitHub Actions una volta al giorno e salva titolo, artisti, data,
descrizione, tracklist e audio di tutti gli episodi. L'app cerca in questo file.
"""
import json
import os
import re
import unicodedata
import urllib.request

API = "https://strapi.lyl.live/graphql"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "lyl.json")
UA = {"User-Agent": "Mozilla/5.0 (personal radio player)", "Content-Type": "application/json"}
Q = """query($l:Int!,$s:Int){ episodes(pagination:{limit:$l,start:$s}, sort:["startAt:desc"]) {
  documentId title artists startAt mixcloud soundcloud audio { url } description tracks image { url formats } } }"""
PAGE = 200
ST = "https://static.lyl.live/uploads/"   # prefisso comune, tolto per alleggerire il file


def short(u):
    return u[len(ST):] if u.startswith(ST) else u


def words(*parts):
    """Parole uniche (minuscole, senza accenti) di titolo, artisti, descrizione e tracklist:
    servono solo per cercare; descrizione e tracklist complete l'app le chiede a LYL quando suona."""
    t = unicodedata.normalize("NFD", " ".join(parts).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    seen, out = set(), []
    for w in re.findall(r"[a-z0-9]{2,}", t):
        if w not in seen:
            seen.add(w)
            out.append(w)
    return " ".join(out)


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
            t, a = (e.get("title") or "").strip(), e.get("artists") or ""
            row = {"id": e.get("documentId") or "", "t": t, "a": a, "d": (e.get("startAt") or "")[:10], "img": short(small),
                   "w": words(t, a, e.get("description") or "", e.get("tracks") or "")}
            if au:
                row["au"] = short(au)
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
