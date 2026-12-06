"""
Bygger datafilerna till "Insyn" – en översikt över regeringens statsråd och riksdagens ledamöter.

Källor (all öppen data):
  * regeringen.se/sveriges-regering/  – vilka som sitter i regeringen just nu
  * data.riksdagen.se                  – ledamotsdata, biografi, motioner, voteringar

Kör:  python build.py
Resultat: site/data/ministrar.json, ledamoter.json, betankanden.json + site/data/person/<slug>.json
"""
import csv
import html
import io
import zipfile
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "site" / "data"
CACHE = ROOT / ".cache"
# Hur länge ett cachat API-svar räknas som färskt. Gamla riksmötens voteringspaket ändras inte och sparas för alltid.
CACHE_TIMMAR = float(os.environ.get("INSYN_CACHE_TIMMAR", "20"))
REG = "https://www.regeringen.se"
RD = "https://data.riksdagen.se"
# Riksmöten vi hämtar voteringar för. Statsråd röstar inte medan de sitter i regeringen,
# så vi går tillbaka till 2014 för att fånga deras tid som vanliga ledamöter.
RIKSMOTEN = [f"{y}/{(y + 1) % 100:02d}" for y in range(2014, 2027)]

sys.stdout.reconfigure(encoding="utf-8")


def farsk(path, timmar=None):
    if not path.exists():
        return False
    timmar = CACHE_TIMMAR if timmar is None else timmar
    return timmar < 0 or (time.time() - path.stat().st_mtime) < timmar * 3600


def fetch(url, cache=True):
    CACHE.mkdir(exist_ok=True)
    key = CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", url)[-180:] + ".cache")
    if cache and farsk(key):
        return key.read_text(encoding="utf-8")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "insyn-build/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8", errors="replace")
            key.write_text(text, encoding="utf-8")
            time.sleep(0.15)  # var snäll mot API:et
            return text
        except Exception as e:  # noqa: BLE001
            print(f"  ! {e} ({url}), försöker igen", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Kunde inte hämta {url}")


def rd_json(path, **params):
    params["utformat"] = "json"
    return json.loads(fetch(f"{RD}/{path}/?{urllib.parse.urlencode(params)}"))


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).replace("­", "").strip()


# ---------------------------------------------------------------- regeringen
def hamta_regeringen():
    page = fetch(f"{REG}/sveriges-regering/", cache=False)
    links = re.findall(r'<a[^>]+href="(/sveriges-regering/([^/"]+)/([^/"]+)/)"[^>]*>(.*?)</a>', page, flags=re.S)
    dept_names = dict(
        (slug, clean(txt))
        for slug, txt in re.findall(r'<a[^>]+href="/sveriges-regering/([^/"]+)/"[^>]*>(.*?)</a>', page, flags=re.S)
    )
    seen, ministrar = set(), []
    for href, dept, slug, txt in links:
        txt = clean(txt)
        if "," not in txt or href in seen:
            continue
        seen.add(href)
        namn, titel = [t.strip() for t in txt.split(",", 1)]
        ministrar.append({
            "namn": namn,
            "titel": titel[0].upper() + titel[1:],
            "departement": dept_names.get(dept, dept),
            "regeringen_url": REG + href,
        })
    # porträtt från respektive statsrådssida
    for m in ministrar:
        p = fetch(m["regeringen_url"])
        img = re.search(r'src="(/globalassets/[^"]*bilder-statsradssidor/[^"?]+)', p)
        m["bild_regeringen"] = REG + img.group(1) + "?width=300" if img else None
    return ministrar


# ---------------------------------------------------------------- riksdagen
def hitta_person(namn):
    delar = namn.split()
    for i in range(1, len(delar)):
        fnamn, enamn = " ".join(delar[:i]), " ".join(delar[i:])
        d = rd_json("personlista", fnamn=fnamn, enamn=enamn, rdlstatus="samtliga")
        hits = [h for h in as_list(d["personlista"].get("person")) if h.get("intressent_id")]
        if hits:
            # flera träffar: välj den med senast avslutade/pågående uppdrag
            def senast(p):
                return max([u.get("tom") or "9999" for u in as_list((p.get("personuppdrag") or {}).get("uppdrag"))] or [""])
            return sorted(hits, key=lambda p: (bool(p.get("status")), senast(p)))[-1]
    return None


def biografi(p):
    out = defaultdict(list)
    for u in as_list((p.get("personuppgift") or {}).get("uppgift")):
        if u.get("typ") == "biografi":
            out[u["kod"]] += [x for x in as_list(u.get("uppgift")) if x]
        elif u.get("kod") == "sv" and u.get("typ") == "titlar":
            out["Titel"] += as_list(u.get("uppgift"))
    return dict(out)


def uppdrag(p):
    res = []
    for u in as_list((p.get("personuppdrag") or {}).get("uppdrag")):
        if u.get("typ") not in ("uppdrag", "Departement", "kammaruppdrag", "partiuppdrag", "talmansuppdrag", "Riksdagsorgan"):
            continue
        namn = ", ".join(x for x in as_list(u.get("uppgift")) if isinstance(x, str) and x) or u.get("organ_kod")
        if u["typ"] == "kammaruppdrag":
            # för kammaruppdrag innehåller "uppgift" ersättarnas namn (med datum), inte organet
            ers = list(dict.fromkeys(re.sub(r"\s*\d{4}-\d\d-\d\d.*$", "", x).strip()
                                     for x in as_list(u.get("uppgift")) if isinstance(x, str) and x))
            namn = "Riksdagen" + (f" (ledig – ersätts av {', '.join(ers)})" if u.get("status") == "Ledig" and ers else "")
        res.append({
            "typ": u["typ"], "roll": u.get("roll_kod"), "organ": namn,
            "from": (u.get("from") or "")[:10], "tom": (u.get("tom") or "")[:10], "status": u.get("status") or "",
        })
    res.sort(key=lambda r: r["from"], reverse=True)
    return res


def motioner(iid):
    res, sida = [], 1
    while True:
        d = rd_json("dokumentlista", doktyp="mot", iid=iid, sort="datum", sortorder="desc", sz=200, p=sida)["dokumentlista"]
        for x in as_list(d.get("dokument")):
            intr = as_list((x.get("dokintressent") or {}).get("intressent"))
            forst = next((i for i in intr if i.get("intressent_id") == iid), {})
            res.append({
                "datum": (x.get("datum") or "")[:10], "rm": x.get("rm"), "bet": x.get("beteckning"),
                "titel": x.get("titel"), "undertitel": x.get("undertitel"),
                "url": "https://www.riksdagen.se/sv/dokument-och-lagar/dokument/motion/_" + x["dok_id"],
                "medforfattare": max(len(intr) - 1, 0), "forstanamn": forst.get("ordning") == "1",
            })
        if not d.get("@nasta_sida"):
            break
        sida += 1
    return res


def fetch_bin(url, permanent=False):
    CACHE.mkdir(exist_ok=True)
    key = CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", url)[-180:] + ".bin")
    if farsk(key, -1 if permanent else None):
        return key.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "insyn-build/0.1"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    key.write_bytes(data)
    return data


def bet_titlar(rm):
    t, sida = {}, 1
    while True:
        d = rd_json("dokumentlista", doktyp="bet", rm=rm, sz=500, p=sida)["dokumentlista"]
        for x in as_list(d.get("dokument")):
            t[f"{rm}:{x['beteckning']}"] = [x.get("titel") or x["beteckning"], x.get("dok_id")]
        if not d.get("@nasta_sida"):
            break
        sida += 1
    return t


ROST_KOD = {"Ja": "J", "Nej": "N", "Avstår": "A", "Frånvarande": "F"}


def ladda_voteringar():
    """Läser Riksdagens voteringsdataset (ett per riksmöte) och räknar ut partiets linje i varje votering.

    Returnerar (per_person, betankanden):
      per_person[iid] = lista av [datum, rm, bet, punkt, rost, avviker]  (rost: J/N/A/F)
      avviker = 1 om personen röstade annorlunda än majoriteten av de närvarande i sitt parti.
    """
    per_person, betankanden = defaultdict(list), {}
    for rm in RIKSMOTEN:
        url = f"{RD}/dataset/votering/votering-{rm.replace('/', '')}.csv.zip"
        try:
            raw = fetch_bin(url, permanent=rm not in RIKSMOTEN[-2:])  # bara de två senaste kan ändras
        except Exception as e:  # noqa: BLE001
            print(f"  ! inget voteringsdataset för {rm} ({e})")
            continue
        z = zipfile.ZipFile(io.BytesIO(raw))
        rader = list(csv.reader(io.StringIO(z.read(z.namelist()[0]).decode("utf-8-sig", errors="replace"))))
        # kolumner: rm, bet, votering_id, punkt, namn, iid, parti, valkrets, röst, avser, valkretsnr, kön, född, datum
        partiröster = defaultdict(Counter)
        for r in rader:
            if len(r) >= 14 and r[8] in ("Ja", "Nej", "Avstår"):
                partiröster[(r[2], r[6])][r[8]] += 1
        linje = {}
        for k, c in partiröster.items():
            (top, n), *rest = c.most_common(2) + [(None, 0)]
            linje[k] = top if n > rest[0][1] else None  # oavgjort inom partiet = ingen linje
        for r in rader:
            if len(r) < 14:
                continue
            rost = ROST_KOD.get(r[8], "F")
            pl = linje.get((r[2], r[6])) if r[6] not in ("-", "") else None
            avviker = int(rost != "F" and pl is not None and r[8] != pl)
            per_person[r[5]].append([r[13][:10], r[0], r[1], int(r[3] or 0), rost, avviker])
        betankanden.update(bet_titlar(rm))
        print(f"  {rm}: {len(rader):,} röster".replace(",", " "))
    for v in per_person.values():
        v.sort(key=lambda x: (x[0], x[2], x[3]), reverse=True)
    return per_person, betankanden


def rost_sammanstallning(roster):
    """Statistik per riksmöte + närvaro och partitrohet de senaste 12 månaderna."""
    stat = defaultdict(lambda: {"J": 0, "N": 0, "A": 0, "F": 0, "avv": 0})
    for d, rm, *_x, rost, avv in roster:
        stat[rm][rost] += 1
        stat[rm]["avv"] += avv
    grans = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    senaste = [r for r in roster if r[0] >= grans]
    narvarande = [r for r in senaste if r[4] != "F"]
    alla_narv = [r for r in roster if r[4] != "F"]
    return {
        "per_rm": dict(stat),
        "narvaro_12m": round(100 * len(narvarande) / len(senaste)) if senaste else None,
        "voteringar_12m": len(senaste),
        "avvikelser": sum(r[5] for r in roster),
        "avvikelser_andel": round(100 * sum(r[5] for r in alla_narv) / len(alla_narv), 1) if alla_narv else None,
    }


# ---------------------------------------------------------------- ekonomiska intressen
MANUELL = ROOT / "manuell_data" / "intressen.json"
# Riksdagens votering 2026-01-30 om att publicera registret på nätet (bet. 2025/26:KU19 punkt 10).
# Ja = utskottets förslag (avslå = publicera inte), Nej = reservation (S, V) om att publicera.
REGISTER_VOTERING = "d92d04a1-4793-488e-8afb-0e1db4649971"
BOLAG_SUFFIX = r"(?:AB|HB|KB|Holding|Invest|Consult|Group|Partners?|Kapital|Capital|Ltd|Inc|Oy|AS|ASA|GmbH)"
BOLAG_RE = re.compile(rf"^(?P<namn>.+\b{BOLAG_SUFFIX})\b(?:\s*\(publ\))?\s*(?P<per>\d{{2,4}}\s*[–-]\s*\d{{0,4}}|\d{{2,4}})?")
ROLL_PREFIX = re.compile(r"^(?:(?:anställning|styrelseledamot|styrelseordförande|ordförande|vice ordförande|ledamot|suppleant|"
                         r"konsult|vd|grundare|delägare|ägare|revisor|revisorssuppleant|partner|rådgivare|anställd)\b[\s,]*)+", re.I)


def dela_poster(text):
    return [x.strip().rstrip(".") for x in re.split(r"\.\s+(?=[A-ZÅÄÖ0-9])", text) if x.strip()]


def hitta_bolag(post):
    """Plockar ut bolagsnamn ur t.ex. 'Styrelseledamot X 10–17, DocuNordic AB 15–17 och IP-Only AB 15–18'."""
    res = []
    for seg in re.split(r",\s*|\s+och\s+", post):
        m = BOLAG_RE.match(ROLL_PREFIX.sub("", seg.strip()))
        if m and len(m.group("namn")) > 3:
            per = (m.group("per") or "").replace(" ", "")
            res.append({"namn": m.group("namn").strip(), "period": per, "pagaende": per.endswith(("–", "-"))})
    return res


def tolka_post(raw, kalla):
    return {"text": raw, "kalla": kalla, "bolag": hitta_bolag(raw),
            "pagaende": bool(re.search(r"\d{2,4}\s*[–-]\s*$", raw))}


def kopplingar_fran_biografi(bio):
    poster = []
    for kalla in ("Uppdrag inom förenings- och näringsliv", "Anställningar", "Uppdrag inom statliga myndigheter m.m."):
        for text in bio.get(kalla, []):
            poster += [tolka_post(x, kalla) for x in dela_poster(text)]
    return poster


def las_manuell():
    if not MANUELL.exists():
        return {}
    d = json.loads(MANUELL.read_text(encoding="utf-8"))
    return {k: v for k, v in d.get("personer", {}).items() if v.get("poster") or v.get("inga_intressen")}


def register_votering():
    d = json.loads(fetch(f"{RD}/votering/{REGISTER_VOTERING}/json"))["votering"]
    per_parti = defaultdict(Counter)
    for v in as_list(d["dokvotering"]["votering"]):
        per_parti[v["parti"] if v["parti"] != "-" else "Partilösa"][v["rost"]] += 1
    return {
        "datum": "2026-01-30", "bet": "2025/26:KU19", "punkt": "10",
        "url": "https://www.riksdagen.se/sv/dokument-och-lagar/dokument/betankande/_HD01KU19",
        "per_parti": {p: dict(c) for p, c in per_parti.items()},
    }


def personpaket(p, roster, extra=None):
    """Bygger (listrad, detalj) för en person i Riksdagens data."""
    iid = p["intressent_id"]
    mot = motioner(iid)
    bio = biografi(p)
    koppl = kopplingar_fran_biografi(bio)
    sam = rost_sammanstallning(roster)
    rad = dict(
        id=iid, namn=f"{p['tilltalsnamn']} {p['efternamn']}", parti=p.get("parti") or None, fodd=p.get("fodd_ar"),
        valkrets=p.get("valkrets"), bild=p.get("bild_url_192"), status=p.get("status") or "",
        riksdagsledamot=bool(mot or roster or p.get("valkrets")),
        antal_motioner=len(mot), antal_roster=sum(1 for r in roster if r[4] != "F"),
        antal_bolag=sum(len(k["bolag"]) for k in koppl),
        narvaro_12m=sam["narvaro_12m"], avvikelser=sam["avvikelser"], avvikelser_andel=sam["avvikelser_andel"],
    )
    rad.update(extra or {})
    detalj = dict(rad, biografi=bio, uppdrag=uppdrag(p), motioner=mot, kopplingar=koppl, rost_statistik=sam,
                  roster=[r for r in roster if r[4] != "F"],
                  riksdagen_url=f"https://www.riksdagen.se/sv/ledamoter-och-partier/ledamot/_{iid}")
    return rad, detalj


def skriv(slug, detalj):
    (OUT / "person" / f"{slug}.json").write_text(json.dumps(detalj, ensure_ascii=False, separators=(",", ":")),
                                                 encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "person").mkdir(exist_ok=True)
    print("Läser voteringar …")
    roster, betankanden = ladda_voteringar()
    (OUT / "betankanden.json").write_text(json.dumps(betankanden, ensure_ascii=False, separators=(",", ":")),
                                          encoding="utf-8")
    manuell = las_manuell()

    print("Hämtar regeringen …")
    ministrar = hamta_regeringen()
    lista = []
    for i, m in enumerate(ministrar, 1):
        print(f"[statsråd {i}/{len(ministrar)}] {m['namn']}")
        slug = m["regeringen_url"].rstrip("/").rsplit("/", 1)[-1]
        p = hitta_person(m["namn"])
        bas = dict(m, slug=slug)
        if p:
            rad, detalj = personpaket(p, roster.get(p["intressent_id"], []), bas)
            rad["namn"] = detalj["namn"] = m["namn"]
            rad["bild"] = detalj["bild"] = p.get("bild_url_192") or m["bild_regeringen"]
        else:
            rad = dict(bas, id=None, parti=None, bild=m["bild_regeringen"], riksdagsledamot=False)
            detalj = dict(rad)
        rad["register_inhamtat"] = slug in manuell
        detalj["register"] = manuell.get(slug)
        skriv(slug, dict(detalj, **{k: rad[k] for k in ("register_inhamtat",)}))
        lista.append(rad)

    print("Hämtar riksdagens ledamöter …")
    personer = [x for x in as_list(rd_json("personlista")["personlista"].get("person")) if x.get("intressent_id")]
    ledamoter = []
    for i, p in enumerate(personer, 1):
        iid = p["intressent_id"]
        rad, detalj = personpaket(p, roster.get(iid, []), {"slug": f"ledamot-{iid}"})
        detalj["register"] = manuell.get(rad["slug"])
        skriv(rad["slug"], detalj)
        ledamoter.append(rad)
        if i % 25 == 0 or i == len(personer):
            print(f"  {i}/{len(personer)}")
    ledamoter.sort(key=lambda r: r["namn"])

    meta = {"uppdaterad": datetime.now(timezone.utc).isoformat(timespec="minutes"), "riksmoten": RIKSMOTEN,
            "register_votering": register_votering(), "ministrar": lista}
    (OUT / "ministrar.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "ledamoter.json").write_text(json.dumps({"ledamoter": ledamoter}, ensure_ascii=False, separators=(",", ":")),
                                        encoding="utf-8")
    print(f"Klart → {OUT}  ({len(lista)} statsråd, {len(ledamoter)} ledamöter)")


if __name__ == "__main__":
    main()
