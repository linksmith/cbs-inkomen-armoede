#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""CBS-cijfers ophalen zonder de bekende fouten.

Gebruik:  python3 cbs.py <opdracht> [opties]     (python3 cbs.py help)

Alleen de standaardbibliotheek van Python: er hoeft niets geinstalleerd te worden.
Het script stopt met uitleg (exitcode 2) als een keuze dubbelzinnig is, een tabel is
stopgezet of een kolom leeg is. Het gokt niet.
"""
import argparse
import csv
import difflib
import gzip
import hashlib
import html
import json
import math
import os
import re
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

HIER = Path(__file__).resolve().parent.parent
KENNIS = HIER / "kennis" / "tabellen.json"
DATA = HIER / "data"
API = "https://opendata.cbs.nl/ODataApi/odata/"        # snel, hooguit 10.000 rijen
FEED = "https://opendata.cbs.nl/ODataFeed/odata/"      # traag, in pagina's
CATALOGUS = "https://opendata.cbs.nl/ODataCatalog/Tables"
CACHE = Path(os.environ.get("CBS_CACHE") or Path.home() / ".cache" / "cbs-skill")
MAX_RIJEN = 400_000
DAG = 86400

NIVEAUS = {"NL": "land", "LD": "landsdeel", "PV": "provincie", "CR": "COROP-gebied",
           "AM": "arbeidsmarktregio", "GM": "gemeente", "WK": "wijk", "BU": "buurt"}
MEERVOUD = {"nederland": "NL", "land": "NL", "landelijk": "NL", "landsdelen": "LD",
            "provincies": "PV", "provincie": "PV", "corop": "CR", "coropgebieden": "CR",
            "arbeidsmarktregio's": "AM", "arbeidsmarktregios": "AM",
            "gemeenten": "GM", "gemeentes": "GM", "gemeente": "GM",
            "wijken": "WK", "wijk": "WK", "buurten": "BU", "buurt": "BU"}
ALIAS = {"den haag": "'s-gravenhage", "den bosch": "'s-hertogenbosch",
         "friesland": "fryslan", "sudwest fryslan": "sudwest-fryslan"}
SYNONIEM = {"arm": "armoede", "arme": "armoede", "armen": "armoede", "armoe": "armoede",
            "gemeente": "regio", "gemeenten": "regio", "provincie": "regio", "provincies": "regio",
            "gemeentes": "regio", "regionaal": "regio", "wijk": "wijken", "buurt": "buurten",
            "rijkdom": "vermogen", "rijk": "vermogen", "rijken": "vermogen", "salaris": "inkomen",
            "loon": "inkomen", "inkomens": "inkomen", "werkend": "werkenden", "zzp": "werkenden",
            "kind": "kinderen", "uitkering": "bijstand", "schulden": "schuld",
            "auto": "wegvoertuigen", "ov": "openbaar vervoer", "voorzieningen": "nabijheid",
            "gini": "ongelijkheid"}


class Stop(Exception):
    """Een bewuste stop met uitleg: geen programmeerfout."""


class TeGroot(Exception):
    """De snelle API weigert meer dan 10.000 rijen."""


def zeg(*delen):
    print(*delen)


# ---------------------------------------------------------------- tekst en getallen

def plat(tekst):
    t = unicodedata.normalize("NFKD", str(tekst or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().lower()


def nl(getal, dec=None):
    """Getal in Nederlandse notatie: 1.234,5"""
    if getal is None:
        return "-"
    if dec is None:
        dec = 0 if float(getal).is_integer() else min(3, len(repr(float(getal)).split(".")[1]))
    s = f"{getal:,.{dec}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def leesbaar(w, eenheid):
    """38,6 bij eenheid '1 000 euro' -> '38.600 euro'."""
    if w is None:
        return "geen cijfer"
    e = eenheid.strip()
    m = re.match(r"(?:x )?1 ?000\b\s*(.*)", e)
    if m:
        return f"{nl(round(w * 1000))} {m[1]}".strip()
    if e.startswith("mld"):
        return f"{nl(w)} miljard {e[3:].strip()}".strip()
    if e.startswith("mln"):
        return f"{nl(w)} miljoen {e[3:].strip()}".strip()
    if e == "%":
        return f"{nl(w, max(1, decimalen([w])))} procent"
    return nl(w) + ("" if e in ("waarde", "Getal", "aantal", "Aantal") else f" {e}")


def decimalen(getallen):
    return max([0 if float(g).is_integer() else min(3, len(repr(float(g)).split(".")[1])) for g in getallen if g is not None] or [0])


def lees_getal(tekst):
    """'7,0' '7.4' '0.714' '1.234' '1.234,5' '521 duizend' -> float"""
    return lees_met_stap(tekst)[0]


def lees_met_stap(tekst):
    """(getal, stap): stap is de kleinste eenheid waarop het getal is opgeschreven. 7,4 -> 0,1; 521 duizend -> 1000."""
    s = plat(tekst)
    for weg in ("%", "procentpunten", "procentpunt", "procent", "euro", "+"):
        s = s.replace(weg, "")
    s, factor = s.strip(), 1.0
    for woord, f in (("duizend", 1e3), ("miljoen", 1e6), ("mln", 1e6), ("miljard", 1e9), ("mld", 1e9)):
        if woord in s:
            s, factor = s.replace(woord, "").strip(), f
    s = s.replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+", s):        # 1.234 is duizendtal; 0.714 en 7.4 zijn decimalen
        s = s.replace(".", "")
    try:
        getal = float(s)
    except ValueError:
        raise Stop(f"'{tekst}' is geen getal. Schrijf bijvoorbeeld 7,0 of 521000 of '521 duizend'.")
    stap = 10.0 ** -len(s.split(".")[1]) if "." in s else 1.0
    if factor == 1 and stap == 1:                               # 521000 is op duizendtallen, 1000 op honderdtallen
        if abs(getal) >= 10_000 and getal % 1000 == 0:
            stap = 1000.0
        elif abs(getal) >= 1000 and getal % 100 == 0:
            stap = 100.0
    return getal * factor, stap * factor


def schaal(eenheid):
    """Waarmee je een CBS-waarde vermenigvuldigt om het echte getal te krijgen."""
    e = eenheid.strip().lower()
    if re.match(r"(x )?1 ?000\b", e):
        return 1e3
    if re.match(r"(x )?(1 ?000 ?000\b|mln|miljoen)", e):
        return 1e6
    if re.match(r"(x )?(mld|miljard)", e):
        return 1e9
    return 1.0


def tabeltekst(koppen, rijen):
    rijen = [[str(c) for c in r] for r in rijen]
    b = [max([len(k)] + [len(r[i]) for r in rijen]) for i, k in enumerate(koppen)]
    uit = ["  ".join(k.ljust(b[i]) for i, k in enumerate(koppen)),
           "  ".join("-" * x for x in b)]
    uit += ["  ".join(c.ljust(b[i]) for i, c in enumerate(r)) for r in rijen]
    return "\n".join(x.rstrip() for x in uit)


# ---------------------------------------------------------------- internet

def _context():
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs():                      # python.org-Python op een Mac
        for pad in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
            if os.path.exists(pad):
                ctx.load_verify_locations(pad)
                break
    return ctx


_CTX = None
_OUDSTE = [time.time()]                             # oudste gegevens die in deze opdracht zijn gebruikt


def web(url, houdbaar=DAG / 2, pogingen=3):
    """JSON ophalen, met cache en herkansing. Zonder verbinding: oude cache met melding."""
    global _CTX
    _CTX = _CTX or _context()
    bestand = CACHE / (hashlib.sha256(url.encode()).hexdigest()[:32] + ".json.gz")
    if bestand.exists() and time.time() - bestand.stat().st_mtime < houdbaar:
        try:
            data = json.loads(gzip.decompress(bestand.read_bytes()))
            if "UntypedDataSet" in url:
                _OUDSTE[0] = min(_OUDSTE[0], bestand.stat().st_mtime)
            return data
        except (OSError, ValueError, EOFError):
            pass                                    # kapotte cache: opnieuw ophalen
    fout = None
    for poging in range(pogingen):
        try:
            verzoek = urllib.request.Request(url, headers={"User-Agent": "cbs-open-data-client"})
            with urllib.request.urlopen(verzoek, timeout=60, context=_CTX) as antwoord:
                ruw = antwoord.read()
            data = json.loads(ruw)
            try:
                CACHE.mkdir(parents=True, exist_ok=True)
                tijdelijk = bestand.with_suffix(f".{os.getpid()}.{time.monotonic_ns()}.tmp")
                tijdelijk.write_bytes(gzip.compress(ruw, 3))
                os.replace(tijdelijk, bestand)
            except OSError:
                pass                                # geen schijfruimte of rechten: dan zonder cache
            return data
        except urllib.error.HTTPError as e:
            fout = f"CBS antwoordt met fout {e.code}"
            if e.code == 500 and b"10000 records" in e.read():
                raise TeGroot()
            if e.code in (400, 404):
                raise Stop(f"{fout} op {url}")
        except (urllib.error.URLError, OSError, ValueError) as e:
            fout = f"geen goede verbinding met CBS ({getattr(e, 'reason', e)})"
            if "CERTIFICATE" in str(fout).upper():
                raise Stop("Python op deze computer mist certificaten. Start het script met "
                           "'uv run cbs.py ...' in plaats van 'python3 cbs.py ...'.")
        time.sleep(1.5 * (poging + 1))
    if bestand.exists() and time.time() - bestand.stat().st_mtime < 7 * DAG:
        if "UntypedDataSet" in url:
            _OUDSTE[0] = min(_OUDSTE[0], bestand.stat().st_mtime)
        dag = datetime.fromtimestamp(bestand.stat().st_mtime).strftime("%d-%m-%Y %H:%M")
        zeg(f"LET OP: {fout}. Ik gebruik de kopie van {dag}.")
        return json.loads(gzip.decompress(bestand.read_bytes()))
    raise Stop(f"{fout}. Controleer de wifi en probeer het over een minuut opnieuw.")


def url_van(basis, pad, **opties):
    q = "&".join(f"${k}={urllib.parse.quote(str(v))}" for k, v in opties.items() if v is not None)
    return f"{basis}{pad}?$format=json" + ("&" + q if q else "")


def rijen(tabel, entiteit, filter_=None, select=None):
    """Alle rijen. Boven 10.000 weigert de snelle API; dan via de feed, bladzij voor bladzij.

    Vertrouw niet op /$count: die negeert $filter en geeft altijd de hele tabel (gezien 26-12-2026).
    """
    try:
        return web(url_van(API, f"{tabel}/{entiteit}", filter=filter_, select=select))["value"]
    except TeGroot:
        zeg("Even geduld: meer dan 10.000 rijen, dat duurt ongeveer 4 seconden per 10.000 ...")
    uit, volgende = [], url_van(FEED, f"{tabel}/{entiteit}", filter=filter_, select=select)
    while volgende:
        d = web(volgende)
        uit += d["value"]
        volgende = d.get("odata.nextLink")
        if len(uit) > MAX_RIJEN:
            raise Stop(f"Deze selectie heeft meer dan {nl(MAX_RIJEN)} rijen. Kies minder jaren, regio's of kenmerken.")
    return uit


# ---------------------------------------------------------------- catalogus en tabellen

def catalogus():
    if not hasattr(catalogus, "lijst"):
        d = web(CATALOGUS + "?$format=json&$select=Identifier,Title,Period,Modified,OutputStatus,"
                "Language,ShortDescription", houdbaar=DAG)["value"]
        for r in d:
            r["Identifier"] = r["Identifier"].strip()
        catalogus.lijst = [r for r in d if r["Language"].strip().lower().startswith("nl")]
    return catalogus.lijst


def kennis():
    if not hasattr(kennis, "d"):
        kennis.d = json.loads(KENNIS.read_text(encoding="utf-8"))
    return kennis.d


def kern(titel):
    """Titel zonder jaartallen en regio-indeling: gelijk voor elke editie van een tabel."""
    t = re.sub(r"\([^)]*\)", " ", plat(titel))
    t = re.sub(r"[\d'*,;.\-]+|\bt/m\b|\bindeling\b|\bregio-indeling\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def edities(titel):
    """Alle actuele edities van dezelfde tabel, nieuwste eerst."""
    jaar = lambda r: max([int(j) for j in re.findall(r"20\d\d", r["Title"])] or [0])
    zelfde = [r for r in catalogus() if r["OutputStatus"] == "Regulier" and kern(r["Title"]) == kern(titel)]
    return sorted(zelfde, key=lambda r: (jaar(r), r["Modified"]), reverse=True)


class Tabel:
    def __init__(self, naam, toch=False):
        gezocht = naam.strip().upper()
        rij = next((r for r in catalogus() if r["Identifier"].upper() == gezocht), None)
        if rij is None:
            raise Stop(f"Tabel '{naam}' bestaat niet in de catalogus van CBS. Verzin nooit een "
                       "tabelnummer: zoek met 'cbs.py zoek <woorden>'.")
        self.id, self.titel, self.rij = rij["Identifier"], rij["Title"].strip(), rij
        self.k = kennis()["tabellen"].get(self.id, {})
        self.stopgezet = rij["OutputStatus"] != "Regulier"
        self.opvolger = next((r for r in edities(self.titel) if r["Identifier"] != self.id), None)
        if self.stopgezet and not toch:
            raise Stop(self.stopmelding())
        with ThreadPoolExecutor(2) as ex:
            a = ex.submit(web, url_van(API, self.id + "/DataProperties"))
            b = ex.submit(web, url_van(API, self.id + "/TableInfos"))
            props, self.info = a.result()["value"], b.result()["value"][0]
        groep = {p["ID"]: p for p in props if p["Type"] == "TopicGroup"}
        self.maten, self.dims = [], []
        for p in props:
            if p["Type"] == "TopicGroup":
                continue
            if p["Type"] != "Topic":
                self.dims.append(p["Key"])
                continue
            pad, ouder = [p["Title"].strip()], p.get("ParentID")
            while ouder in groep:
                pad.insert(0, groep[ouder]["Title"].strip())
                ouder = groep[ouder].get("ParentID")
            self.maten.append({
                "key": p["Key"], "titel": p["Title"].strip(), "pad": " > ".join(pad),
                "eenheid": self.k.get("eenheid", {}).get(p["Key"], (p.get("Unit") or "").strip()),
                "label": self.k.get("namen", {}).get(p["Key"], p["Title"].strip()),
                "uitleg": re.sub(r"\s+", " ", p.get("Description") or "").strip()})
        for veld in ("pad", "key"):                             # veel CBS-tabellen herhalen titels, soms met een andere eenheid
            tel = {}
            for m in self.maten:
                tel[m["label"]] = tel.get(m["label"], 0) + 1
            for m in self.maten:
                if tel[m["label"]] > 1:
                    m["label"] = m["pad"] if veld == "pad" else f"{m['pad']} [{m['key']}]"
        self._codes = {}

    def stopmelding(self):
        m = [f"Tabel {self.id} is door CBS STOPGEZET: '{self.titel}'."]
        if self.k.get("stop"):
            m.append(self.k["stop"])
        elif self.opvolger:
            m.append(f"Gebruik de opvolger: {self.opvolger['Identifier']} '{self.opvolger['Title'].strip()}'.")
        else:
            m.append("Ik vind geen opvolger met dezelfde titel. Zoek met 'cbs.py zoek <woorden>'.")
        m.append("Alleen als je bewust de oude reeks wilt: zet --toch achter de opdracht en vermeld "
                 "in de tekst dat de reeks is stopgezet.")
        return "\n".join(m)

    @property
    def regio(self):
        return next((d for d in self.dims if d in ("RegioS", "WijkenEnBuurten")), None)

    @property
    def tijd(self):
        return next((d for d in self.dims if d == "Perioden"), None)

    @property
    def jaar(self):
        """Het jaar van een tabel zonder perioden, zoals Kerncijfers wijken en buurten 2024."""
        return (re.findall(r"20\d\d", self.titel) or re.findall(r"20\d\d", self.info.get("Period") or "") or [""])[-1]

    @property
    def link(self):
        return f"https://opendata.cbs.nl/#/CBS/nl/dataset/{self.id}/table"

    def codes(self, dim):
        if dim not in self._codes:
            uit = []
            for c in rijen(self.id, dim):
                titel = (c["Title"] or "").strip()
                uit.append({"ruw": c["Key"], "code": c["Key"].strip(), "titel": titel, "status": (c.get("Status") or "").strip(),
                            "plat": plat(titel)})
            self._codes[dim] = uit
        return self._codes[dim]

    # --- keuzes, zonder gokken

    def maat(self, tekst):
        t = plat(tekst)
        for naam, (plus, min_, label) in self.k.get("afgeleid", {}).items():
            if t == naam:
                basis = next(m for m in self.maten if m["key"] == plus)
                return {"key": naam, "titel": label, "label": label, "pad": label, "eenheid": basis["eenheid"], "uitleg": "", "som": (plus, min_)}
        for m in self.maten:
            if t in (plat(m["key"]), plat(m["key"]).rsplit("_", 1)[-1]):
                return m
        for veld in ("titel", "pad"):
            raak = [m for m in self.maten if plat(m[veld]) == t]
            if len(raak) == 1:
                return raak[0]
        woorden = [w for w in re.split(r"[\s,>/]+", t) if w]
        raak = [m for m in self.maten if all(w in plat(m["pad"] + " " + m["key"]) for w in woorden)]
        if len(raak) == 1:
            return raak[0]
        vaak = [m for m in self.maten if m["key"] in self.k.get("vaak", [])]
        vaak += [self.maat(n) for n in self.k.get("afgeleid", {})]
        kies = vaak + [m for m in (raak or self.maten) if m not in vaak]
        lijst = "\n".join(f"  {m['key']}: {m['titel']} ({m['eenheid']})" + ("   <- meest gebruikt" if m in vaak else "") for m in kies[:14])
        reden = "past op meer kolommen" if raak else "past op geen enkele kolom"
        raise Stop(f"--meet '{tekst}' {reden} van {self.id}. Neem de sleutel over:\n{lijst}"
                   + (f"\n  ... nog {len(kies) - 14}; alles: cbs.py tabel {self.id}" if len(kies) > 14 else ""))

    def standaard(self, dim):
        vast = self.k.get("standaard", {}).get(dim)
        codes = self.codes(dim)
        if dim in self.k.get("keuzehulp", {}):
            return None
        if vast:
            for c in codes:
                if plat(c["titel"]) == plat(vast):
                    return c
        raak = [c for c in codes if re.match(r"(totaal|alle )", plat(c["titel"]))
                or plat(c["titel"]) in ("particuliere huishoudens", "uitkeringen totaal", "waarde")]
        return raak[0] if len(raak) == 1 else None

    def keuze(self, kies):
        """--kies 'Dimensie=waarde' of alleen 'waarde' -> {dim: [codes]}"""
        uit = {}
        over = [d for d in self.dims if d not in (self.regio, self.tijd)]
        for k in kies or []:
            naam, _, waarde = k.partition("=") if "=" in k else ("", "", k)
            dims = [d for d in over if plat(naam) in plat(d)] if naam else over
            if not dims:
                raise Stop(f"Tabel {self.id} heeft geen kenmerk '{naam}'. Wel: {', '.join(over) or 'geen'}.")
            if waarde.strip() == "*" and len(dims) == 1:
                uit[dims[0]] = self.codes(dims[0])
                continue
            w = plat(waarde)
            alle = [(d, c) for d in dims for c in self.codes(d)]
            raak = [x for x in alle if w in (plat(x[1]["code"]), plat(x[1]["titel"]))]
            raak = raak or [x for x in alle if plat(x[1]["titel"]).split(": ")[-1] == w]
            raak = raak or [x for x in alle if all(p in plat(x[1]["titel"]) for p in w.split())]
            if len(raak) != 1:
                deel = [x for x in alle if any(p[:6] in plat(x[1]["titel"]) for p in w.split() if len(p) > 3)]
                toon = "\n".join(f"  --kies \"{d}={c['titel']}\"" for d, c in (raak or deel or alle)[:25])
                raise Stop(f"--kies '{k}' past op {len(raak)} waarden." + (" Lijkt op:" if deel and not raak else " Kies er een:")
                           + f"\n{toon}\nAlle waarden: cbs.py codes {self.id} " + "  of  ".join(dims))
            uit.setdefault(raak[0][0], []).append(raak[0][1])
        for d in over:
            if d not in uit:
                s = self.standaard(d)
                if s is None:
                    toon = "\n".join(f"  --kies \"{d}={c['titel']}\"" for c in self.codes(d)[:60])
                    hulp = self.k.get("keuzehulp", {}).get(d, "")
                    raise Stop(f"Kenmerk '{d}' heeft geen totaal. Kies zelf, de keuze verandert het cijfer. {hulp}\n{toon}")
                uit[d] = [s]
        return uit

    def perioden(self, tekst):
        if not self.tijd:
            jaar = self.jaar
            gevraagd = re.findall(r"(?:19|20)\d\d", tekst or "")
            if jaar and any(j != jaar for j in gevraagd):
                ander = [e for e in edities(self.titel) if any(j in e["Title"] for j in gevraagd)]
                raise Stop(f"Tabel {self.id} gaat alleen over {jaar}, niet over {', '.join(gevraagd)}."
                           + (" Andere edities: " + "; ".join(f"{e['Identifier']} {e['Title'].strip()}" for e in ander[:4]) + "." if ander else ""))
            return None
        codes = self.codes(self.tijd)
        jaren = [c for c in codes if "JJ" in c["code"]]
        basis = jaren or codes
        t = plat(tekst or "laatste")
        if t in ("laatste", "nieuwste", "recent"):
            if jaren and codes[-1]["code"][:4] > basis[-1]["code"][:4]:
                zeg(f"LET OP: er zijn nieuwere cijfers per kwartaal of maand, tot en met {codes[-1]['titel']}. Vraag ze op met --periode \"{codes[-1]['titel']}\".")
            return [basis[-1]]
        if t in ("alles", "alle", "*"):
            return basis
        m = re.fullmatch(r"(\d{4})\s*(?:-|t/m|tot en met|tot)\s*(\d{4})", t)
        if m:
            uit = [c for c in basis if m[1] <= c["code"][:4] <= m[2]]
            gevraagd = {str(j) for j in range(int(m[1]), int(m[2]) + 1)}
            mist = sorted(gevraagd - {c["code"][:4] for c in uit})
            if uit and mist:
                zeg(f"LET OP: deze tabel heeft geen cijfers over {', '.join(mist)}.")
        else:
            uit = []
            for x in [plat(x) for x in tekst.split(",") if x.strip()]:
                raak = [c for c in codes if x in (plat(c["titel"]), plat(c["code"]))] or [c for c in basis if c["code"][:4] == x]
                if not raak:
                    raise Stop(f"Periode '{x}' zit niet in {self.id}. Beschikbaar: {basis[0]['titel']} tot en met {basis[-1]['titel']}"
                               + (f"; per kwartaal of maand tot en met {codes[-1]['titel']}" if codes[-1] is not basis[-1] else "") + ".")
                uit += [c for c in raak if c not in uit]
            uit.sort(key=lambda c: c["code"])
        if not uit:
            raise Stop(f"Periode '{tekst}' zit niet in {self.id}. Beschikbaar: "
                       f"{basis[0]['titel']} tot en met {basis[-1]['titel']}.")
        return uit

    def regios(self, tekst):
        """Geeft (filter op code-begin of lijst codes, omschrijving)."""
        t = plat(tekst)
        if t in MEERVOUD:
            return MEERVOUD[t], None
        m = re.fullmatch(r"(gemeenten|gemeentes|wijken|buurten)\s+(?:in|van|binnen)\s+(?:de |het )?(?:provincie |gemeente )?(.+)", t)
        if m and m[1].startswith("gemeent"):
            prov = zoek_provincie(m[2])
            codes = {g["code"] for g in gebieden() if g["provincie_code"] == prov[0]}
            return None, [c for c in self.codes(self.regio) if c["code"] in codes]
        if m:
            gm = self.een_regio("gemeente " + m[2])
            return ("WK" if m[1] == "wijken" else "BU") + gm["code"][2:], None
        return None, [self.een_regio(tekst)]

    def een_regio(self, tekst):
        t, soort = plat(tekst), None
        if not any(c["plat"] == t and c["code"][:2] in ("GM", "PV") for c in self.codes(self.regio)):   # 'Wijk bij Duurstede' is geen wijk
            for woord, pre in (("gemeente ", "GM"), ("provincie ", "PV"), ("wijk ", "WK"), ("buurt ", "BU"), ("corop ", "CR")):
                if t.startswith(woord):
                    t, soort = t[len(woord):], pre
                    break
        t = ALIAS.get(t, t)
        kaal = lambda c: re.sub(r"\s*\([^)]*\)\s*$", "", re.sub(r"^(wijk|buurt) [\d ]+ ", "", c["plat"]))
        alle = self.codes(self.regio)
        waarin = re.fullmatch(r"(.+?) (?:in|te) (.+)", t) if self.regio == "WijkenEnBuurten" else None
        if waarin and not any(c["plat"] == t for c in alle):
            g = self.een_regio("gemeente " + waarin[2])
            t, alle = waarin[1], [c for c in alle if c["code"][2:6] == g["code"][2:] and c["code"][:2] in ("WK", "BU")]
        raak = [c for c in alle if c["code"].lower() == t]
        raak = raak or [c for c in alle if t in c["plat"] and t in (c["plat"], kaal(c)) and (not soort or c["code"].startswith(soort))]
        if len(raak) > 1:                       # COROP en arbeidsmarktregio alleen op verzoek
            smal = [c for c in raak if c["code"][:2] in ("GM", "PV")]
            raak = smal if smal else raak
        if len(raak) == 1:
            return raak[0]
        if raak:
            gm = {g["code"][2:]: g["naam"] for g in gebieden()}
            toon = "\n".join(f"  --regio {c['code']}   {c['titel']} ({NIVEAUS.get(c['code'][:2], '?')}"
                             + (f" in {gm.get(c['code'][2:6], '?')}" if c["code"][:2] in ("WK", "BU") else "") + ")" for c in raak[:25])
            if raak[0]["code"][:2] in ("WK", "BU"):
                toon += "\n  Staat de juiste gemeente er niet bij? Dan heet het daar anders. Zoek met --regio \"<naam> in <gemeente>\"."
            raise Stop(f"'{tekst}' kan op meer gebieden slaan. Zijn het er twee: haal beide op en laat beide zien. Zijn het er meer: "
                       f"vraag de gebruiker welke. Gebruik de code:\n{toon}")
        namen = {}
        for c in alle:
            namen.setdefault(kaal(c), []).append(c)
        gm = {g["code"][2:]: g["naam"] for g in gebieden()}
        lijkt = [f"{c['titel']}" + (f" ({gm.get(c['code'][2:6], '?')}, {c['code']})" if c["code"][:2] in ("WK", "BU") else f" ({c['code']})")
                 for n in ([t] if t in namen else []) + difflib.get_close_matches(t, namen, 8, 0.6 if waarin else 0.72) for c in namen[n][:4]][:12]
        for f in kennis().get("fusies", []):
            if plat(f["oud"]) == t:
                samen = [x["oud"] for x in kennis()["fusies"] if x["nieuw"] == f["nieuw"]]
                raise Stop(f"{f['oud']} is sinds {f['jaar']} geen gemeente meer en hoort bij {f['nieuw']} (daarin opgegaan: {', '.join(samen)}). "
                           f"Gebruik --regio \"{f['nieuw']}\". CBS heeft de eerdere jaren omgerekend naar die nieuwe gemeente. Zeg erbij dat het cijfer over "
                           f"heel {f['nieuw']} gaat, niet over {f['oud']} alleen.")
        raise Stop(f"Regio '{tekst}' staat niet in {self.id}. "
                   + (" Lijkt op: " + ", ".join(lijkt) if lijkt else
                      " Let op: een woonplaats is vaak geen gemeente. Zoek op in welke gemeente die ligt."))


def gebieden():
    if not hasattr(gebieden, "d"):
        with open(DATA / "gemeenten.csv", encoding="utf-8", newline="") as f:
            gebieden.d = list(csv.DictReader(f))
    return gebieden.d


def zoek_provincie(naam):
    n = ALIAS.get(plat(naam), plat(naam))
    for g in gebieden():
        if n in (plat(g["provincie"]), g["provincie_code"].lower()):
            return g["provincie_code"], g["provincie"]
    raise Stop(f"'{naam}' is geen provincie. Kies uit: {', '.join(sorted({g['provincie'] for g in gebieden()}))}.")


# ---------------------------------------------------------------- ophalen

def waarde_van(ruw):
    """(getal, reden). Een ontbrekend cijfer wordt nooit 0."""
    t = str(ruw).strip() if ruw is not None else ""
    if t == "":
        return None, "leeg: bestaat niet of is nog niet gepubliceerd"
    if t == ".":
        return None, "geheim, onbekend of onvoldoende betrouwbaar"
    try:
        return float(t), ""
    except ValueError:
        return None, "tekst: " + t


def haal(tab, meet, regio=None, periode=None, kies=None):
    """Lijst van dicts: een rij per regio x periode x kenmerk x maat."""
    if not meet:
        raise Stop(f"Zeg welke kolom je wilt met --meet. {tab.id} heeft onder meer:\n" + "\n".join(
            f"  {m['key']}: {m['titel']} ({m['eenheid']})" for m in sorted(tab.maten, key=lambda m: m["key"] not in tab.k.get("vaak", []))[:14]))
    maten = [tab.maat(m) for m in meet]
    keuze, per = tab.keuze(kies), tab.perioden(periode)
    delen = []
    of = lambda dim, codes: "(" + " or ".join(f"{dim} eq '{c['ruw']}'" for c in codes) + ")"
    for d, codes in keuze.items():
        if len(codes) < len(tab.codes(d)):
            delen.append(of(d, codes))
    if per and len(per) < len(tab.codes(tab.tijd)):
        delen.append(of(tab.tijd, per))
    namen = {}
    if tab.regio:
        stukken, los = [], []
        for r in regio or ["nederland"]:
            begin, codes = tab.regios(r)
            if begin:
                stukken.append(f"startswith({tab.regio},'{begin}')")
            else:
                los += codes
        for i in range(0, len(los), 60):
            stukken.append(of(tab.regio, los[i:i + 60]))
        delen.append("(" + " or ".join(stukken) + ")")
        gm = {g["code"][2:]: g["naam"] for g in gebieden()}
        namen = {c["code"]: c["titel"] + (f" ({gm[c['code'][2:6]]})" if c["code"][:2] in ("WK", "BU") and c["code"][2:6] in gm else "")
                 for c in tab.codes(tab.regio)}
    elif regio and [plat(r) for r in regio] not in (["nederland"], ["land"], ["landelijk"]):
        raise Stop(f"Tabel {tab.id} heeft alleen cijfers voor heel Nederland, niet per regio. "
                   "Zoek een tabel met 'regio' of 'wijken en buurten' in de titel.")
    kolommen = list(dict.fromkeys([d for d in tab.dims] + [k for m in maten for k in m.get("som", (m["key"],))]))
    ruw = rijen(tab.id, "UntypedDataSet", " and ".join(delen) or None, ",".join(kolommen))
    titels = {d: {c["ruw"].strip(): c for c in codes} for d, codes in keuze.items()}
    tijd = {c["code"]: c for c in per or []}
    vast_jaar = tab.jaar
    uit = []
    for r in ruw:
        code = (r.get(tab.regio) or "").strip() if tab.regio else "NL01"
        p = tijd.get((r.get(tab.tijd) or "").strip()) if tab.tijd else None
        for m in maten:
            if "som" in m:
                (w, reden), (af, reden2) = waarde_van(r.get(m["som"][0])), waarde_van(r.get(m["som"][1]))
                w, reden = (None, reden or reden2) if w is None or af is None else (round(w - af, 1), "")
            else:
                w, reden = waarde_van(r.get(m["key"]))
            rij = {"regio_code": code, "regio": namen.get(code, "Nederland"),
                   "niveau": NIVEAUS.get(code[:2], "?"), "periode": p["titel"] if p else vast_jaar,
                   "voorlopig": "ja" if p and "voorlopig" in p["status"].lower() else ("nee" if p else ""),
                   "maat": m["label"], "waarde": w, "eenheid": m["eenheid"], "geen_cijfer_omdat": reden}
            for d in keuze:
                c = titels[d].get((r.get(d) or "").strip())
                rij[d] = c["titel"] if c else (r.get(d) or "").strip()
            uit.append(rij)
    if not uit:
        raise Stop("CBS geeft voor deze combinatie geen enkele rij terug. Controleer jaar en regio.")
    volgorde = {c["titel"]: i for i, c in enumerate(sorted(per or [], key=lambda c: c["code"]))}
    uit.sort(key=lambda r: volgorde.get(r["periode"], 0))       # oud naar nieuw, wat de bron ook geeft
    return uit, maten, keuze


def haal_gevuld(tab, meet, regio, periode, kies):
    """Als haal(), maar 'laatste' betekent: de laatste periode waarvoor deze selectie cijfers heeft."""
    uit, maten, keuze = haal(tab, meet, regio, periode, kies)
    if tab.tijd and plat(periode or "laatste") in ("laatste", "nieuwste", "recent") and all(r["waarde"] is None for r in uit):
        codes = [c["titel"] for c in tab.codes(tab.tijd)]
        zelfde = [c["titel"] for c in tab.codes(tab.tijd) if c["code"][4:6] == tab.codes(tab.tijd)[-1]["code"][4:6]]
        for titel in reversed(zelfde[-13:-1] if len(codes) > 1 else []):
            u, m, k = haal(tab, meet, regio, titel, kies)
            if any(r["waarde"] is not None for r in u):
                zeg(f"LET OP: over {uit[0]['periode']} zijn er voor deze selectie nog geen cijfers. Ik gebruik {titel}, de laatste periode met cijfers.")
                return u, m, k
    return uit, maten, keuze


def inwoners_erbij(tab, uit, regio):
    """Bij wijken en buurten hoort het aantal inwoners: een kantorenpark is geen armoedebuurt."""
    kolom = tab.k.get("inwoners")
    if not kolom or not any(r["niveau"] in ("wijk", "buurt") for r in uit):
        return
    inw, _, _ = haal(tab, [kolom], regio)
    tel = {r["regio_code"]: r["waarde"] for r in inw}
    for r in uit:
        n = r["inwoners"] = tel.get(r["regio_code"])
        personen = r["eenheid"] == "%" and plat(r["maat"]).startswith("personen")
        r["geschat_aantal"] = float(round(r["waarde"] * n / 100, -1)) if personen and r["waarde"] is not None and n else None


def leeg_melding(tab, maten, uit):
    """Kolom helemaal leeg? Zoek de nieuwste editie waarin hij wel gevuld is."""
    if any(r["waarde"] is not None for r in uit):
        return
    namen = [plat(m["titel"]) for m in maten]
    for e in edities(tab.titel):
        if e["Identifier"] == tab.id:
            continue
        ander = Tabel(e["Identifier"])
        zelfde = [m for m in ander.maten if plat(m["titel"]) in namen]
        if not zelfde or not ander.regio:
            continue
        r = rijen(ander.id, "UntypedDataSet", f"startswith({ander.regio},'NL')", zelfde[0]["key"])
        if r and waarde_van(r[-1][zelfde[0]["key"]])[0] is not None:
            raise Stop(f"De kolom '{maten[0]['titel']}' is nog LEEG in {tab.id} ({tab.titel}). "
                       f"De nieuwste editie met cijfers is {ander.id} ({ander.titel}). Gebruik die, en "
                       "noem het jaar van die editie in de tekst.")
    raise Stop(f"Er is geen enkel cijfer voor deze selectie in {tab.id}: {uit[0]['geen_cijfer_omdat']}. "
               "Dat is niet hetzelfde als nul. Kies een groter gebied, een ander jaar of een ander kenmerk.")


# ---------------------------------------------------------------- uitvoer

def onderzoeksmap():
    m = Path(os.environ.get("CBS_UIT") or "onderzoek")
    m.mkdir(parents=True, exist_ok=True)
    return m


def schoon(naam):
    return re.sub(r"[^a-z0-9]+", "-", plat(naam)).strip("-")[:70] or "cijfers"


def bestandsnaam(eigen, *delen):
    """Eigen naam: zoals getypt. Anders: leesbaar begin plus een code die bij de hele selectie hoort."""
    if eigen:
        return re.sub(r"[^A-Za-z0-9_-]+", "-", unicodedata.normalize("NFKD", eigen).encode("ascii", "ignore").decode().removesuffix(".csv")
                      if hasattr(str, "removesuffix") else re.sub(r"\.csv$", "", eigen)).strip("-") or "cijfers"
    code = hashlib.sha256(json.dumps(delen, ensure_ascii=False).encode()).hexdigest()[:4]
    return schoon("-".join(str(x) for d in delen for x in (d if isinstance(d, (list, tuple)) else [d]) if x))[:60].strip("-") + "-" + code


def schrijf(uit, naam, bron=""):
    pad = onderzoeksmap() / (naam + ".csv")
    uit = [{**r, "bron": bron} for r in uit] if bron else uit
    with open(pad, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(uit[0]), delimiter=";")
        w.writeheader()
        for r in uit:
            w.writerow({k: ("" if v is None else str(v).replace(".", ",") if isinstance(v, float) else v)
                        for k, v in r.items()})
    return pad


def lees(pad):
    kandidaten = [Path(pad), Path(str(pad) + ".csv"), onderzoeksmap() / Path(pad).name, onderzoeksmap() / (Path(pad).name + ".csv")]
    pad = next((k for k in kandidaten if k.is_file()), Path(pad))
    try:
        with open(pad, encoding="utf-8-sig", newline="") as f:
            d = list(csv.DictReader(f, delimiter=";"))
    except OSError:
        raise Stop(f"Bestand '{pad}' bestaat niet. Maak het eerst met 'cbs.py haal ...'.")
    if not d or "waarde" not in d[0]:
        raise Stop(f"'{pad}' is niet gemaakt door 'cbs.py haal'.")
    for r in d:
        r["waarde"] = float(r["waarde"].replace(",", ".")) if r["waarde"] else None
    return d


def logboek(regels):
    pad = onderzoeksmap() / "logboek.md"
    nieuw = not pad.exists()
    with open(pad, "a", encoding="utf-8") as f:
        if nieuw:
            f.write("# Logboek\n\nElke opdracht, bron en keuze, zodat een ander het kan narekenen.\n")
        f.write(f"\n## {datetime.now():%d-%m-%Y %H:%M}\n`cbs.py {' '.join(sys.argv[1:])}`\n\n")
        f.write("\n".join(f"- {r}" for r in regels) + "\n")


def is_procent(eenheid):
    return "%" in eenheid


def rang(getallen):
    """Rangnummers met gedeelde plaatsen (hoogste = 1)."""
    volg = sorted(getallen, reverse=True)
    return lambda w: (volg.index(w) + 1, volg.count(w))


def verschil(a, b, eenheid):
    d = round(b - a, 6)
    teken = "+" if d > 0 else ""
    if is_procent(eenheid):
        return f"{teken}{nl(round(d, 1), 1)} procentpunt"
    klein = "000" in eenheid and "euro" not in eenheid and a < 10      # afgerond op 100: procent zegt dan niets
    pct = f" ({'+' if d > 0 else ''}{nl(round(100 * d / a, 1), 1)} procent)" if a > 0 and b >= 0 and not klein else ""
    return f"{teken}{leesbaar(round(d, 3), eenheid)}{pct}"


def toon(uit, tab, keuze, landelijk=None, min_inwoners=500):
    """Kort overzicht: ranglijst, reeks of allebei. Rangnummers alleen tussen gelijke gebieden."""
    extra = [d for d in keuze if len(keuze[d]) > 1]
    for maat in dict.fromkeys(r["maat"] for r in uit):
        deel = [r for r in uit if r["maat"] == maat]
        eenheid, dec = deel[0]["eenheid"], decimalen(r["waarde"] for r in deel)
        dec = max(dec, 1) if eenheid == "%" or eenheid.startswith("x 1 000") else dec
        g_ = lambda w: nl(w, dec)
        voorbeeld = next((r["waarde"] for r in deel if r["waarde"]), None)
        zeg(f"\n{maat} ({eenheid})" + (f"; lees {g_(voorbeeld)} als {leesbaar(voorbeeld, eenheid)}" if voorbeeld and "000" in eenheid else ""))
        per = list(dict.fromkeys(r["periode"] for r in deel))
        ster = lambda p: p + ("*" if any(r["voorlopig"] == "ja" for r in deel if r["periode"] == p) else "")
        groepen = {}
        for r in deel:
            groepen.setdefault((r["regio_code"],) + tuple(r[d] for d in extra), {})[r["periode"]] = r
        een_regio = len({s[0] for s in groepen}) == 1
        naam = lambda s: " | ".join(([] if een_regio and extra else [next(iter(groepen[s].values()))["regio"]]) + list(s[1:]))
        if len(per) > 1:
            toon_reeksen(groepen, per, ster, naam, g_, eenheid, extra)
        elif extra:
            toon_groepen(groepen, per[0], ster, naam, g_, een_regio)
        else:
            toon_ranglijst(groepen, per[0], ster, naam, g_, eenheid, landelijk.get(maat) if landelijk else None, min_inwoners)


def toon_reeksen(groepen, per, ster, naam, g_, eenheid, extra):
    w = lambda s, p: groepen[s][p]["waarde"] if p in groepen[s] else None
    if len(groepen) <= 4:
        zeg(tabeltekst(["periode"] + [naam(s) for s in groepen], [[ster(p)] + [g_(w(s, p)) for s in groepen] for p in per]))
        for s in groepen:
            punt = [(p, w(s, p)) for p in per if w(s, p) is not None]
            if len(punt) > 1:
                zeg(f"Verschil {naam(s)}, {punt[0][0]} tot {punt[-1][0]}: {verschil(punt[0][1], punt[-1][1], eenheid)}")
        return
    eerst, laatst = per[0], per[-1]
    alle = [(s, w(s, eerst), w(s, laatst)) for s in groepen if None not in (w(s, eerst), w(s, laatst))]
    alle.sort(key=lambda x: round(x[2] - x[1], 6))
    toonper = per if len(per) <= 9 else [eerst, laatst]
    kop = ["wat"] + [ster(p) for p in toonper] + [f"verschil {eerst}-{laatst}"]
    rij = lambda x: [naam(x[0])] + [g_(w(x[0], p)) for p in toonper] + [verschil(x[1], x[2], eenheid)]
    land = [x for x in alle if x[0][0].startswith("NL")] if not extra else []
    paren = [x for x in alle if x not in land]
    neer, op = [x for x in paren if x[2] < x[1]], [x for x in paren if x[2] > x[1]]
    if len(paren) <= 25:
        zeg("Van sterkste daling naar sterkste stijging:\n" + tabeltekst(kop, [rij(x) for x in paren]))
    else:
        zeg("Sterkste daling:\n" + tabeltekst(kop, [rij(x) for x in neer[:10]]) if neer else "Sterkste daling: geen. Nergens is het cijfer gedaald.")
        zeg("Sterkste stijging:\n" + tabeltekst(kop, [rij(x) for x in op[::-1][:10]]) if op else "Sterkste stijging: geen. Nergens is het cijfer gestegen.")
    zeg(f"Gedaald: {len(neer)}, gelijk: {len(paren) - len(neer) - len(op)}, gestegen: {len(op)}; zonder vergelijking: {len(groepen) - len(alle)} (een van beide jaren ontbreekt).")
    if land:
        zeg("Ter vergelijking:\n" + tabeltekst(kop, [rij(x) for x in land]))
    if len(per) > 2:
        zeg("LET OP: het beginjaar bepaalt de uitkomst. Kijk ook naar de jaren ertussen voordat je een trend noemt.")


def toon_groepen(groepen, p, ster, naam, g_, een_regio):
    """Verschillende groepen naast elkaar: geen rangnummers, want groepen overlappen."""
    w = lambda s: groepen[s][p]["waarde"]
    regios = list(dict.fromkeys(s[0] for s in groepen))
    if not een_regio and len(regios) <= 6:
        titel = {s[0]: groepen[s][p]["regio"] for s in groepen}
        soorten = list(dict.fromkeys(s[1:] for s in groepen))
        zeg(tabeltekst(["groep"] + [titel[r] for r in regios], [[" | ".join(k)] + [g_(w((r,) + k)) if (r,) + k in groepen else "-" for r in regios] for k in soorten]))
    else:
        goed = sorted((s for s in groepen if w(s) is not None), key=lambda s: -w(s))
        zeg(tabeltekst(["groep", ster(p) or "waarde"], [[naam(s), g_(w(s))] for s in goed[:80]]))
        zeg(f"Zonder cijfer: {len(groepen) - len(goed)}." + (f" Alleen de hoogste 80 van {len(goed)} getoond." if len(goed) > 80 else ""))
    zeg("LET OP: groepen overlappen (een zzp'er staat ook bij zelfstandigen). Tel ze niet op en noem geen 'nummer 1' van alle soorten door elkaar.")


def toon_ranglijst(groepen, p, ster, naam, g_, eenheid, landelijk, min_inwoners):
    w = lambda s: groepen[s][p]["waarde"]
    niveau = {s[0][:2] for s in groepen}
    inw = {s: groepen[s][p].get("inwoners") for s in groepen}
    met = any(x is not None for x in inw.values())
    kop = ["wat", ster(p) or "waarde"] + (["inwoners"] if met else [])
    cel = lambda s: [naam(s), g_(w(s))] + ([nl(inw[s])] if met else [])
    if len(niveau - {"NL"}) > 1 or len(groepen) - ("NL" in niveau) < 3:      # wijk naast gemeente naast land: geen wedstrijd
        zeg(tabeltekst(kop, [cel(s) for s in groepen]))
        leeg = [f"{naam(s)}: {groepen[s][p]['geen_cijfer_omdat']}" for s in groepen if w(s) is None]
        if leeg:
            zeg("Geen cijfer (dat is niet nul): " + "; ".join(leeg))
        return
    if "NL" in niveau:
        s = next(x for x in groepen if x[0].startswith("NL"))
        landelijk = w(s) if landelijk is None else landelijk
        groepen = {k: g for k, g in groepen.items() if k != s}
    goed = sorted((s for s in groepen if w(s) is not None), key=lambda s: -w(s))
    if len(groepen) > 20 and len(goed) < len(groepen) / 2:
        zeg(f"GEEN RANGLIJST: {len(groepen) - len(goed)} van de {len(groepen)} gebieden hebben geen cijfer. Wat overblijft is geen goede doorsnee. "
            "De csv heeft de cijfers die er zijn. Neem een groter gebied of een andere kolom.")
        return
    klein = [s for s in goed if met and (inw[s] or 0) < min_inwoners]
    if klein and len(klein) < len(goed):
        weg = set(klein)
        goed = [s for s in goed if s not in weg]
    else:
        klein = []
    plek = rang([w(s) for s in goed])
    rij = lambda s: [("gedeeld " if plek(w(s))[1] > 1 else "") + str(plek(w(s))[0])] + cel(s)
    zeg(tabeltekst(["plaats"] + kop, [rij(s) for s in (goed if len(goed) <= 40 else goed[:10])]))
    if len(goed) > 40:
        zeg("  ...\nLaagste:\n" + tabeltekst(["plaats"] + kop, [rij(s) for s in goed[-6:]]))
    schat = sorted(((groepen[s][p]["geschat_aantal"], s) for s in goed if groepen[s][p].get("geschat_aantal")), reverse=True)
    if len(schat) > 1:
        zeg("Hoogste AANTAL in plaats van percentage (geschat: percentage x inwoners, schrijf 'ongeveer'):\n"
            + tabeltekst(["wat", "ongeveer", "van inwoners"], [[naam(s), nl(n), nl(inw[s])] for n, s in schat[:5]]))
    if klein:
        zeg(f"Niet in de ranglijst: {len(klein)} gebieden met minder dan {min_inwoners} inwoners. Daar bepalen enkele huishoudens het percentage. "
            f"Hoogste: {naam(klein[0])}, {g_(w(klein[0]))} bij {nl(inw[klein[0]])} inwoners. Ze staan wel in de csv. Andere grens: --min-inwoners 2000.")
    if met and len(goed) > 5:
        zeg(f"CONTROLEER nummer 1 voor je hem noemt: cbs.py profiel {goed[0][0]}. Bovenaan staan vaak een opvanglocatie, instelling of studentenflat, geen gewone buurt.")
    zonder = len(groepen) - len(goed) - len(klein)
    zeg(f"Met cijfer: {len(goed) + len(klein)}; zonder cijfer: {zonder}" + (" (geheim, onbekend of niet van toepassing; dat is niet nul)" if zonder else "") + ".")
    if landelijk is not None:
        zeg(f"Nederland als geheel: {leesbaar(landelijk, eenheid)} (uit dezelfde tabel; reken dit nooit zelf uit als gemiddelde van regio's).")


def plaats_in_lijst(tab, maten, uit, periode, kies):
    """Vraagt iemand naar een gemeente of provincie, zeg dan ook de hoeveelste die is."""
    codes = {r["regio_code"]: r["regio"] for r in uit if r["regio_code"][:2] in ("GM", "PV")}
    if not 1 <= len(codes) <= 3 or len({r["periode"] for r in uit}) != 1:
        return
    for soort, woord in (("GM", "gemeenten"), ("PV", "provincies")):
        hier = {c: n for c, n in codes.items() if c.startswith(soort)}
        if not hier:
            continue
        alles, _, _ = haal(tab, [m["key"] for m in maten if is_procent(m["eenheid"]) or "euro" in m["eenheid"]][:2] or [maten[0]["key"]], [woord], periode, kies)
        for maat in dict.fromkeys(r["maat"] for r in alles):
            lijst = {r["regio_code"]: r["waarde"] for r in alles if r["maat"] == maat and r["waarde"] is not None}
            plek = rang(list(lijst.values()))
            for c, n in hier.items():
                if c in lijst:
                    nr, samen = plek(lijst[c])
                    zeg(f"Plaats van {n}: {'gedeeld ' if samen > 1 else ''}{nr} van {len(lijst)} {woord} (1 = hoogste) bij {maat}.")


def waarschuw(tab, maten, uit, kies):
    alles = plat(" ".join([m["label"] + " " + m["titel"] for m in maten] + [str(k) for k in kies or []] + sorted({r["regio"] for r in uit})[:400] + sorted({r["niveau"] for r in uit})))
    w = [x if isinstance(x, str) else x["t"] for x in tab.k.get("let_op", []) if isinstance(x, str) or any(b in alles for b in x["bij"])]
    if tab.stopgezet:
        w.insert(0, "Deze reeks is stopgezet. Vermeld dat, en leg geen verband met nieuwere armoedecijfers.")
    elif tab.opvolger and not tab.k.get("editie_ok"):
        nieuwste = edities(tab.titel)[0]
        if nieuwste["Identifier"] != tab.id:
            w.insert(0, f"Er is een nieuwere editie: {nieuwste['Identifier']} ({nieuwste['Title'].strip()}).")
    if any(r["voorlopig"] == "ja" for r in uit):
        jaren = sorted({r["periode"] for r in uit if r["voorlopig"] == "ja"})
        w.append(f"Cijfers over {', '.join(jaren)} zijn VOORLOPIG (*). Schrijf dat erbij.")
    if any(m["eenheid"] == "x 1 000" for m in maten) and any(r["niveau"] in ("gemeente", "wijk", "buurt") for r in uit):
        w.append("Aantallen zijn afgerond op 100. Reken er geen percentages mee uit; gebruik de kolom met '%'.")
    if any(r["waarde"] == 0 for r in uit):
        w.append("0,0 is een afgerond cijfer: bij 'x 1 000' betekent het minder dan 50, niet nul. Kijk naar de kolom met '%' en schrijf nooit dat er 'niemand' is.")
    if any(is_procent(m["eenheid"]) for m in maten) and len({r["regio_code"] for r in uit}) > 5:
        w.append("Percentages zijn afgerond op een decimaal: 0,1 verschil kan afronding zijn. Noem gedeelde plaatsen gedeeld.")
    return list(dict.fromkeys(w))


def bronregel(tab, uit):
    per = list(dict.fromkeys(r["periode"] for r in uit))
    jaar = per[0] if len(per) == 1 else f"{per[0]}-{per[-1]}"
    return f"Bron: CBS StatLine, tabel {tab.id} ({tab.titel}), cijfers over {jaar}, geraadpleegd {datetime.fromtimestamp(_OUDSTE[0]):%d-%m-%Y}. {tab.link}"


# ---------------------------------------------------------------- opdrachten

def cmd_start(a):
    zeg(f"Python {sys.version.split()[0]}: goed.")
    t = time.time()
    n = len(catalogus())
    zeg(f"CBS bereikbaar: {nl(n)} tabellen in de catalogus ({nl(round(time.time() - t, 1))} s).")
    kern_ids = [k for k, v in kennis()["tabellen"].items() if not v.get("stop")]
    stil = [i for i in kern_ids if next((r["OutputStatus"] for r in catalogus() if r["Identifier"] == i), "weg") != "Regulier"]
    if stil:
        zeg(f"LET OP: sinds deze skill is gemaakt zijn stopgezet: {', '.join(stil)}. 'cbs.py tabel <nummer>' noemt de opvolger.")
    else:
        zeg(f"Alle {len(kern_ids)} kerntabellen zijn actueel.")
    zeg(f"Resultaten komen in de map: {onderzoeksmap().resolve()}")


def cmd_zoek(a):
    woorden = [plat(w) for w in a.woorden]
    woorden = [SYNONIEM.get(w, w) for w in woorden if w not in ("in", "de", "het", "van", "per", "en", "cbs", "cijfers")]
    if not woorden:
        raise Stop("Geef minstens een zoekwoord, bijvoorbeeld: cbs.py zoek armoede kinderen")
    for w in woorden:
        if any(re.sub(r"\s*\(.*\)", "", plat(g["naam"])) == ALIAS.get(w, w) for g in gebieden()) or any(plat(f["oud"]) == w for f in kennis()["fusies"]):
            zeg(f"'{w}' is een plaats, geen onderwerp. Zoek op onderwerp en geef de plaats mee: haal <tabel> --meet <kolom> --regio \"{w}\"")
    past = lambda k: sum(w[:6] in plat(k["kort"] + " " + k["thema"]) for w in woorden)
    themas = sorted(((past(k), i, k) for i, k in kennis()["tabellen"].items() if not k.get("stop") and past(k)), key=lambda x: -x[0])
    if any(w[:5] == "energ" for w in woorden):
        zeg("ENERGIEARMOEDE staat niet in StatLine maar zit in deze skill: cbs.py energie --regio gemeenten")
    if themas:
        zeg("AANBEVOLEN (gecontroleerd voor deze hackathon):")
        for n, i, k in [x for x in themas if x[0] == themas[0][0]][:8]:
            zeg(f"  {i}  {k['kort']}")

    def punten(r):
        t, o = plat(r["Title"]), plat(r["ShortDescription"])
        if not all(w in t or w in o for w in woorden):
            return 0
        return 1 + 5 * sum(w in t for w in woorden)
    raak = sorted(((punten(r), r["Modified"], r) for r in catalogus() if punten(r)), key=lambda x: x[:2], reverse=True)
    actueel = [r for _, _, r in raak if r["OutputStatus"] == "Regulier"]
    toon_ = [r for _, _, r in raak] if a.ook_oud else actueel
    zeg(f"\nHele catalogus, '{' '.join(woorden)}': {len(actueel)} actuele tabellen, {len(raak) - len(actueel)} stopgezette"
        + ("." if a.ook_oud else " (verborgen; toon ze met --ook-oud)."))
    for r in toon_[:a.max]:
        zeg(f"  {r['Identifier']}  {'[STOPGEZET] ' if r['OutputStatus'] != 'Regulier' else ''}{r['Title'].strip()} | {(r['Period'] or '').strip()}")
    if not toon_:
        zeg("  Niets gevonden. Probeer een enkel, breder Nederlands woord. Niet elk onderwerp staat in StatLine.")


def cmd_tabel(a):
    tab = Tabel(a.tabel, a.toch)
    zeg(f"{tab.id}  {tab.titel}\nStatus: {tab.rij['OutputStatus']} | Periode: {(tab.info.get('Period') or '').strip()} | Gewijzigd: {tab.rij['Modified'][:10]}")
    zeg(tab.link)
    oms = re.sub(r"<[^>]+>", "", tab.info.get("Description") or "").replace("\r", "")
    for kop, eind in (("1. TOELICHTING", "2. DEFINITIES"), ("Definities:", "Verklaring van symbolen")):
        i = oms.find(kop)
        if i >= 0:
            j = oms.find(eind, i)
            tekst = re.sub(r"\s*\n\s*", "\n", oms[i + len(kop):j if j > 0 else None]).strip()
            zeg(f"\n{kop.title().strip('1. :')}:\n{tekst[:a.tekst]}" + (" [...]" if len(tekst) > a.tekst else ""))
    zeg("\nKenmerken (dimensies):")
    for d in tab.dims:
        c = tab.codes(d)
        s = tab.standaard(d) if d not in (tab.regio, tab.tijd) else None
        if d == tab.regio:
            tel = {}
            for x in c:
                tel[NIVEAUS.get(x["code"][:2], "overig")] = tel.get(NIVEAUS.get(x["code"][:2], "overig"), 0) + 1
            zeg(f"  {d}: " + ", ".join(f"{n} x {k}" for k, n in tel.items()))
        elif d == tab.tijd:
            zeg(f"  {d}: {c[0]['titel']} tot en met {c[-1]['titel']} ({c[-1]['status'] or 'status onbekend'})")
        else:
            zeg(f"  {d}: {len(c)} waarden; " + (f"standaard '{s['titel']}'" if s else "GEEN totaal, je moet kiezen")
                + f". Bekijk: cbs.py codes {tab.id} {d}")
    vaak = tab.k.get("vaak", [])
    lijst = sorted(tab.maten, key=lambda m: m["key"] not in vaak)
    if a.kolom:
        lijst = [m for m in lijst if all(x in plat(m["pad"] + " " + m["key"]) for x in plat(a.kolom).split())]
    toon_ = lijst if a.kolom or len(lijst) <= 24 else [m for m in lijst if m["key"] in vaak] + [m for m in lijst if m["key"] not in vaak][:6]
    zeg("\nKolommen (gebruik de sleutel bij --meet):")
    for naam, (_, _, label) in tab.k.get("afgeleid", {}).items():
        zeg(f"  {naam}: {label}   <- wordt berekend")
    for m in toon_:
        zeg(f"  {m['key']}: {m['pad']} ({m['eenheid']})" + ("   <- meest gebruikt" if m["key"] in vaak else ""))
    if len(toon_) < len(lijst):
        zeg(f"  ... en nog {len(lijst) - len(toon_)}. Zoek een kolom: cbs.py tabel {tab.id} --kolom huurwoning")
    if tab.k.get("let_op"):
        zeg("\nLET OP bij deze tabel:")
        for w in tab.k["let_op"]:
            zeg(f"  - {w if isinstance(w, str) else w['t']}")


def cmd_codes(a):
    tab = Tabel(a.tabel, a.toch)
    d = next((x for x in tab.dims if plat(a.dimensie) in plat(x)), None)
    if not d:
        raise Stop(f"'{a.dimensie}' bestaat niet in {tab.id}. Wel: {', '.join(tab.dims)}.")
    w = plat(" ".join(a.zoek))
    raak = [c for c in tab.codes(d) if w in plat(c["titel"]) or w in plat(c["code"])]
    for c in raak[:120]:
        zeg(f"  {c['code']:12} {c['titel']}" + (f" ({c['status']})" if c["status"] else ""))
    zeg(f"{len(raak)} van {len(tab.codes(d))} waarden." + (" Alleen de eerste 120 getoond; voeg een zoekwoord toe." if len(raak) > 120 else ""))


def cmd_haal(a):
    tab = Tabel(a.tabel, a.toch)
    uit, maten, keuze = haal_gevuld(tab, a.meet, a.regio, a.periode, a.kies)
    leeg_melding(tab, maten, uit)
    inwoners_erbij(tab, uit, a.regio)
    zeg(f"Tabel {tab.id}: {tab.titel}")
    gekozen = [f"{d} = {', '.join(c['titel'] for c in cs[:6])}{' ...' if len(cs) > 6 else ''}" for d, cs in keuze.items()]
    if gekozen:
        zeg("Gekozen: " + "; ".join(gekozen))
    land = None
    if tab.regio and all(len(c) == 1 for c in keuze.values()) and len({r["periode"] for r in uit}) == 1 \
            and not any(r["regio_code"].startswith("NL") for r in uit):
        lr, _, _ = haal(tab, a.meet, ["nederland"], uit[0]["periode"] if tab.tijd else None, a.kies)
        land = {r["maat"]: r["waarde"] for r in lr}
    toon(uit, tab, keuze, land, a.min_inwoners)
    if tab.regio and all(len(c) == 1 for c in keuze.values()):
        plaats_in_lijst(tab, maten, uit, uit[0]["periode"] if tab.tijd else None, a.kies)
    lo = waarschuw(tab, maten, uit, a.kies)
    if lo:
        zeg("\nLET OP:")
        for w in lo:
            zeg(f"  - {w}")
    naam = bestandsnaam(a.uit, tab.id, [m["label"] for m in maten], a.regio or ["nederland"], a.periode or "laatste", a.kies or [])
    bron = bronregel(tab, uit)
    pad = schrijf(uit, naam, bron)
    logboek([bron, *gekozen, f"{len(uit)} rijen in {pad.name}, waarvan {sum(r['waarde'] is None for r in uit)} zonder cijfer"])
    zeg(f"\n{bron}\nAlle {nl(len(uit))} rijen: {pad}   (Excel opent dit goed; pandas: read_csv(..., sep=';', decimal=','))")


def check_verschil(a, tab, uit):
    x, y, e = uit[0]["waarde"], uit[1]["waarde"], uit[0]["eenheid"]
    if None in (x, y):
        zeg("NIET TE CONTROLEREN: een van beide jaren heeft geen cijfer.")
        return 1
    d, (ruw, stap) = round(y - x, 6), lees_met_stap(a.waarde)
    kan_pct, wil = x > 0 and y >= 0, abs(ruw)
    pct, richting = 100 * d / x if kan_pct else 0, "GESTEGEN" if d > 0 else "GEDAALD" if d < 0 else "GELIJK GEBLEVEN"
    tekst = plat(a.waarde)
    verkeerd = (tekst.startswith("+") and d < 0) or (tekst.startswith("-") and d > 0)
    zeg(f"{uit[0]['maat']}, {uit[0]['regio']}: {uit[0]['periode']} = {leesbaar(x, e)}, {uit[1]['periode']} = {leesbaar(y, e)}"
        + (" (voorlopig)" if uit[1]["voorlopig"] == "ja" else ""))
    marge = stap / 2 + 1e-9
    punt = abs(abs(d) - wil) <= marge
    zeg(f"Het cijfer is {richting}.")
    if is_procent(e):
        h = 0.05 if decimalen([x, y]) <= 1 else 0.005              # beide cijfers zijn al afgerond
        lo, hi = 100 * ((y - h) / (x + h) - 1), 100 * ((y + h) / (x - h) - 1) if x > h else 0
        zeg(f"Verschil: {nl(d, max(1, decimalen([x, y])))} PROCENTPUNT. Schrijf 'procentpunt', niet 'procent': dat is iets anders.")
        if kan_pct and x > h:
            zeg(f"In procenten is het niet precies te zeggen: door de afronding ligt het ergens tussen {nl(round(lo))} en {nl(round(hi))} procent. Noem dus alleen de procentpunten.")
        zeg("Beide cijfers zijn afgerond op 0,1. Het echte verschil kan 0,1 hoger of lager zijn.")
    else:
        zeg(f"Verschil: {leesbaar(d, e)}" + (f", dat is {nl(round(pct, 1), 1)} procent." if kan_pct else ". Een percentage kan niet: het begincijfer is nul of negatief."))
    goed = punt if is_procent(e) else (kan_pct and "duizend" not in tekst and abs(abs(pct) - wil) <= marge) or punt or abs(abs(d) * schaal(e) - wil) <= marge
    if verkeerd:
        zeg(f"KLOPT NIET: jij schrijft {a.waarde}, maar het cijfer is {richting}.")
        return 1
    zeg("KLOPT als verschil" + (" in procentpunten." if is_procent(e) else ".") if goed else f"KLOPT NIET: {a.waarde}.")
    zeg(bronregel(tab, uit))
    return 0 if goed else 1


def cmd_profiel(a):
    """Wat is dit voor buurt? Naast de gemeente en Nederland."""
    p = kennis()["profiel"]
    tab = Tabel(p["tabel"])
    r = tab.een_regio(a.gebied)
    codes = {c["code"]: c for c in tab.codes(tab.regio)}
    wil = list(dict.fromkeys([r["code"]] + (["GM" + r["code"][2:6]] if r["code"][:2] in ("WK", "BU") else []) + [c for c in codes if c.startswith("NL")]))
    ruw = {x[tab.regio].strip(): x for x in rijen(tab.id, "UntypedDataSet", " or ".join(f"{tab.regio} eq '{codes[c]['ruw']}'" for c in wil))}
    koppen = ["", *(codes[c]["titel"] for c in wil)]
    lijst = []
    for sleutel, label, deler in p["kolommen"]:
        cel = []
        for c in wil:
            w, _ = waarde_van(ruw[c].get(sleutel))
            if w is not None and deler:
                noemer, _ = waarde_van(ruw[c].get(deler))
                w = round(100 * w / noemer, 1) if noemer else None
            cel.append(nl(w))
        lijst.append([label] + cel)
    zeg(f"Profiel van {r['titel']} ({r['code']}), {tab.titel}\n" + tabeltekst(koppen, lijst))
    zeg("\nLees dit als: is het een gewone woonbuurt? Weinig kinderen en ouderen, bijna iedereen buiten Nederland geboren, of heel veel eenpersoonshuishoudens "
        "wijst op opvang, een instelling of studenten. Het cijfer kan dan kloppen, maar het verhaal is een ander. Zoek het adres op en bel de gemeente.")
    zeg(f"Bron: CBS StatLine, tabel {tab.id} ({tab.titel}), geraadpleegd {date.today():%d-%m-%Y}. {tab.link}")


def cmd_check(a):
    """Klopt dit cijfer? Exitcode 0 = klopt, 1 = klopt niet."""
    tab = Tabel(a.tabel, a.toch)
    uit, maten, _ = haal(tab, a.meet, a.regio, a.periode, a.kies)
    if len(set(re.findall(r"(?:19|20)\d\d", a.periode or ""))) > 1 and len(uit) < 2:
        raise Stop("Je vraagt een verschil tussen twee jaren, maar CBS heeft er hier maar een van.")
    if len(uit) == 2 and uit[0]["periode"] != uit[1]["periode"] and uit[0]["regio_code"] == uit[1]["regio_code"]:
        return check_verschil(a, tab, uit)
    if len(uit) != 1:
        raise Stop(f"Een check gaat over een cijfer, of over het verschil tussen twee jaren (--periode 2024,2025); deze selectie geeft er {len(uit)}. Kies een regio, een jaar en een kolom.")
    r, (gevraagd, stap) = uit[0], lees_met_stap(a.waarde)
    if r["waarde"] is None:
        zeg(f"NIET TE CONTROLEREN: CBS geeft voor {r['regio']}, {r['periode']} geen cijfer ({r['geen_cijfer_omdat']}). Dat is niet nul. Probeer --periode alles.")
        return 1
    echt = r["waarde"]
    kandidaten = {echt, echt * schaal(r["eenheid"])}
    gelijk = any(abs(gevraagd - k) <= stap / 2 + 1e-9 * max(1, abs(k)) for k in kandidaten)
    precies = any(abs(gevraagd - k) <= 1e-9 * max(1, abs(k)) for k in kandidaten)
    label = f"{r['maat']}, {r['regio']}, {r['periode']}{' (voorlopig)' if r['voorlopig'] == 'ja' else ''}: {leesbaar(echt, r['eenheid'])}"
    zeg((("KLOPT. " if precies else "KLOPT, afgerond. Precies: ") if gelijk else f"KLOPT NIET. Jij schrijft {a.waarde}; CBS geeft: ") + label)
    zeg(bronregel(tab, uit))
    logboek([f"check {a.waarde}: {'klopt' if gelijk else 'KLOPT NIET'} ({label})"])
    return 0 if gelijk else 1


def _lees_gz(naam):
    with gzip.open(DATA / naam, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _kies_gebied(regio, groot, klein):
    """Rijen uit een meegeleverd bestand voor een --regio."""
    t = plat(regio)
    kaal = lambda naam: re.sub(r"\s*\([^)]*\)\s*$", "", plat(naam))
    if t in MEERVOUD:
        bron = klein if MEERVOUD[t] in ("WK", "BU") else groot
        return [r for r in bron if r["code"].startswith(MEERVOUD[t])]
    m = re.fullmatch(r"gemeent(?:en|es) (?:in|van|binnen) (?:de )?(?:provincie )?(.+)", t)
    if m:
        p = zoek_provincie(m[1])[0]
        codes = {g["code"] for g in gebieden() if g["provincie_code"] == p}
        return [r for r in groot if r["code"] in codes]
    m = re.fullmatch(r"(?:(wijken|buurten)|(.+?)) (?:in|te|van) (?:de )?(?:gemeente )?(.+)", t)
    if m and not any(plat(r["naam"]) == t for r in groot):
        plaats = ALIAS.get(m[3], m[3])
        gm = [g for g in gebieden() if plaats in (plat(g["naam"]), kaal(g["naam"]))]
        if len(gm) != 1:
            raise Stop(f"Gemeente '{m[3]}' is niet gevonden of dubbelzinnig: {[g['naam'] for g in gm]}.")
        binnen = [r for r in klein if r["code"][2:6] == gm[0]["code"][2:]]
        if m[1]:
            return [r for r in binnen if r["code"].startswith("WK" if m[1] == "wijken" else "BU")]
        return [r for r in binnen if m[2] in kaal(r["naam"])]
    soort = "PV" if t.startswith("provincie ") else "GM" if t.startswith("gemeente ") else None
    n = re.sub(r"^(gemeente|provincie) ", "", t)
    n = ALIAS.get(n, n)
    sel = [r for r in groot + klein if n == r["code"].lower()]
    sel = sel or [r for r in groot if n in (plat(r["naam"]), kaal(r["naam"])) and (not soort or r["code"].startswith(soort))]
    keuzes = sorted({(r["code"], r["naam"]) for r in sel})
    if len(keuzes) > 1:
        raise Stop(f"'{regio}' kan op meer gebieden slaan. Haal beide op, of vraag de gebruiker welke: "
                   + "; ".join(f"--regio {c} ({NIVEAUS[c[:2]]} {nm})" for c, nm in keuzes))
    if not sel:
        for f in kennis()["fusies"]:
            if plat(f["oud"]) == n:
                raise Stop(f"{f['oud']} is sinds {f['jaar']} geen gemeente meer. Gebruik --regio \"{f['nieuw']}\" en zeg dat het over heel {f['nieuw']} gaat.")
        lijkt = difflib.get_close_matches(n, sorted({kaal(r["naam"]) for r in groot}), 5, 0.6)
        raise Stop(f"Regio '{regio}' niet gevonden." + (f" Lijkt op: {', '.join(lijkt)}." if lijkt else "") + " Een buurt vind je met --regio \"naam in gemeente\".")
    return sel


def cmd_meegeleverd(a):
    """CBS-maatwerk dat niet in StatLine staat en met de skill meekomt: energiearmoede en autobezit."""
    meta = kennis()[a.opdracht]
    maat = meta["maten"].get(plat(a.meet).replace(" ", "_"))
    if not maat:
        raise Stop("Kies --meet uit:\n" + "\n".join(f"  {k}: {v}" for k, v in meta["maten"].items()))
    kolom, eig = plat(a.meet).replace(" ", "_"), plat(getattr(a, "eigendom", "totaal"))
    groot, klein = _lees_gz(meta["bestand"] + "_gemeente.csv.gz"), _lees_gz(meta["bestand"] + "_buurt.csv.gz")
    sel, gezien = [], set()
    for regio in a.regio or ["nederland"]:
        for r in _kies_gebied(regio, groot, klein):
            if (r["code"], r["jaar"], r["eigendom"]) not in gezien:
                gezien.add((r["code"], r["jaar"], r["eigendom"]))
                sel.append(r)
    jaren = sorted({r["jaar"] for r in groot})
    vraag = plat(a.periode or "laatste")
    m = re.fullmatch(r"(\d{4})(?:\s*-\s*(\d{4}))?", vraag)
    wil = [jaren[-1]] if vraag == "laatste" else jaren if vraag == "alles" else [j for j in jaren if m and m[1] <= j <= (m[2] or m[1])]
    if m and (m[2] or m[1]) > jaren[-1]:
        zeg(f"LET OP: deze bron loopt tot en met {jaren[-1]}." + (" Een schatting voor 2025 staat onderaan." if a.opdracht == "energie" else ""))
    if any(r["code"][:2] in ("WK", "BU") for r in sel) and set(wil) != {meta["jaar_buurt"]}:
        zeg(f"LET OP: voor wijken en buurten is er alleen {meta['jaar_buurt']}.")
        wil = [meta["jaar_buurt"]]
    sel = [r for r in sel if r["jaar"] in wil and (eig == "alle" or plat(r["eigendom"]).startswith(eig))]
    if not sel:
        raise Stop(f"Geen rijen voor deze regio, jaar {a.periode or 'laatste'} en eigendom '{eig}'. Jaren: {jaren[0]} tot en met {jaren[-1]}."
                   + (" Eigendom: totaal, koop, huur (corporatie), huur (overig), alle." if a.opdracht == "energie" else ""))
    gm = {g["code"][2:]: g["naam"] for g in gebieden()}
    naam = lambda r: r["naam"] + (f" ({gm.get(r['code'][2:6], '?')})" if r["code"][:2] in ("WK", "BU") and "(" not in r["naam"] else "")
    uit = [{"regio_code": r["code"], "regio": naam(r), "niveau": NIVEAUS[r["code"][:2]], "periode": r["jaar"],
            "voorlopig": "ja" if r["jaar"] in meta["voorlopig"] else "nee", "maat": maat, "waarde": float(r[kolom]) if r[kolom] else None,
            "eenheid": meta["eenheid"].get(kolom, "%"), "geen_cijfer_omdat": "" if r[kolom] else "niet gepubliceerd: te weinig huishoudens",
            "eigendom": r["eigendom"]} for r in sorted(sel, key=lambda r: r["jaar"])]
    zeg(meta["titel"])
    land = {maat: next((float(r[kolom]) for r in groot if r["code"] == "NL01" and r["jaar"] == wil[-1] and r["eigendom"] == "Totaal"), None)} if eig == "totaal" else None
    toon(uit, None, {"eigendom": [0, 0]} if len({r["eigendom"] for r in uit}) > 1 else {}, land)
    codes = {r["regio_code"] for r in uit}
    if len(wil) == 1 and eig == "totaal" and 1 <= len([c for c in codes if c.startswith("GM")]) <= 3:
        lijst = {r["code"]: float(r[kolom]) for r in groot if r["code"].startswith("GM") and r["jaar"] == wil[0] and r["eigendom"] == "Totaal" and r[kolom]}
        plek = rang(list(lijst.values()))
        for r in uit:
            if r["regio_code"] in lijst:
                nr, samen = plek(lijst[r["regio_code"]])
                zeg(f"Plaats van {r['regio']}: {'gedeeld ' if samen > 1 else ''}{nr} van {len(lijst)} gemeenten (1 = hoogste).")
    if a.opdracht == "energie" and kolom == "energiearm" and eig == "totaal" and any(c.startswith(("GM", "NL")) for c in codes):
        with open(DATA / "energiearmoede_2025_tno.csv", encoding="utf-8", newline="") as f:
            tno = {r["code"]: r for r in csv.DictReader(f)}
        tno["NL01"] = {"naam": "Nederland", "energiearm": "6.0"}
        rijen_ = [tno[c] for c in dict.fromkeys(r["regio_code"] for r in uit) if c in tno]
        if len(rijen_) <= 40:
            zeg("Schatting van TNO voor 2025: " + "; ".join(f"{r['naam']} {nl(float(r['energiearm']), 1)}" for r in rijen_)
                + ". Schrijf 'naar schatting van TNO'. Bron: tabel bij het CBS-nieuwsbericht, https://www.cbs.nl/nl-nl/nieuws/2026/30/afname-energiearmoede-stagneert-in-2025")
    zeg("\nLET OP:")
    for w in meta["let_op"] + ([meta["let_op_buurt"]] if any(c[:2] in ("WK", "BU") for c in codes) else []):
        zeg(f"  - {w}")
    bron = f"Bron: {meta['bron']}, kopie van {meta['opgehaald']}. {meta['url']}"
    pad = schrijf(uit, bestandsnaam(a.uit, a.opdracht, kolom, a.regio or ["nederland"], a.periode or "laatste", eig if eig != "totaal" else ""), bron)
    logboek([bron, f"{len(uit)} rijen in {pad.name}"])
    zeg(f"\n{bron}\nAlle {nl(len(uit))} rijen: {pad}")


def assen(laag, top):
    """Ronde streepjes voor een as: 0, 5, 10, 15 in plaats van 0, 4, 7,9, 11,9."""
    ruw = (top - laag) / 4 or 1
    macht = 10 ** math.floor(math.log10(ruw))
    stap = next(s * macht for s in (1, 2, 2.5, 5, 10) if s * macht >= ruw - 1e-12)
    begin = math.floor(laag / stap + 1e-9) * stap
    uit = [begin]
    while uit[-1] < top - 1e-9:
        uit.append(round(uit[-1] + stap, 10))
    return uit


def _een_reeks(pad):
    """Een csv terugbrengen tot een cijfer per regio, of stoppen."""
    d = lees(pad)
    if len({r["maat"] for r in d}) > 1 or len({r["periode"] for r in d}) > 1:
        raise Stop(f"{pad} bevat meer jaren of kolommen. Haal per bestand een jaar en een kolom op.")
    if len({r["regio_code"] for r in d}) != len(d):
        raise Stop(f"{pad} heeft meer rijen per regio (een extra kenmerk). Kies een waarde per kenmerk.")
    return d


def cmd_koppel(a):
    """Twee bestanden naast elkaar per regio, met samenhang."""
    x, y = ([r for r in _een_reeks(b) if not r["regio_code"].startswith("NL")] for b in (a.een, a.twee))
    if not x or not y:
        raise Stop("Een van de bestanden heeft alleen Nederland. Haal beide op per gemeente, wijk of buurt.")
    nx, ny = {r["regio_code"]: r for r in x}, {r["regio_code"]: r for r in y}
    if {r["niveau"] for r in x} != {r["niveau"] for r in y}:
        raise Stop("De bestanden gaan over verschillende gebiedsniveaus. Haal ze op hetzelfde niveau op.")
    klein = {k for d in (nx, ny) for k, r in d.items() if r.get("inwoners") and float(str(r["inwoners"]).replace(",", ".")) < 500}
    samen = [k for k in nx if k in ny and k not in klein and nx[k]["waarde"] is not None and ny[k]["waarde"] is not None]
    if klein:
        zeg(f"Weggelaten: {len(klein)} gebieden met minder dan 500 inwoners.")
    zeg(f"Gekoppeld: {len(samen)} gebieden. Alleen in 1: {len(set(nx) - set(ny))}, alleen in 2: {len(set(ny) - set(nx))}, zonder cijfer: {len(set(nx) & set(ny)) - len(samen)}.")
    if x[0]["periode"] != y[0]["periode"]:
        zeg(f"LET OP: verschillende jaren ({x[0]['periode']} en {y[0]['periode']}). Vermeld dat.")
    if len(samen) < 10:
        raise Stop("Minder dan 10 gebieden: te weinig om iets over samenhang te zeggen.")
    a_, b_ = [nx[k]["waarde"] for k in samen], [ny[k]["waarde"] for k in samen]

    def pearson(p, q):
        mp, mq = sum(p) / len(p), sum(q) / len(q)
        noemer = math.sqrt(sum((i - mp) ** 2 for i in p) * sum((j - mq) ** 2 for j in q))
        return sum((i - mp) * (j - mq) for i, j in zip(p, q)) / noemer if noemer else 0.0

    def rangen(p):
        volg = sorted(range(len(p)), key=lambda i: p[i])
        uit_, i = [0.0] * len(p), 0
        while i < len(volg):
            j = i
            while j + 1 < len(volg) and p[volg[j + 1]] == p[volg[i]]:
                j += 1
            for q in range(i, j + 1):
                uit_[volg[q]] = (i + j) / 2
            i = j + 1
        return uit_

    r1, r2 = pearson(a_, b_), pearson(rangen(a_), rangen(b_))
    sterk = "vrijwel geen" if abs(r2) < .2 else "zwakke" if abs(r2) < .4 else "matige" if abs(r2) < .6 else "sterke" if abs(r2) < .8 else "zeer sterke"
    zeg(f"\n1 = {x[0]['maat']} ({x[0]['eenheid']}, {x[0]['periode']})\n2 = {y[0]['maat']} ({y[0]['eenheid']}, {y[0]['periode']})")
    zeg(f"Samenhang: {sterk} ({'positief' if r2 > 0 else 'negatief'}); rangcorrelatie {nl(round(r2, 2), 2)}, gewone correlatie {nl(round(r1, 2), 2)}.")
    volg = sorted(range(len(samen)), key=lambda i: a_[i])
    deel_ = [volg[len(volg) * i // 5:len(volg) * (i + 1) // 5] for i in range(5)]
    zeg("\nZo leg je het uit: verdeel de gebieden in vijf even grote groepen, van laag naar hoog op 1.\n" + tabeltekst(
        ["groep", "1 loopt van", "tot", "2, middelste gebied"], [[["laagste vijfde", "tweede", "middelste", "vierde", "hoogste vijfde"][i], nl(a_[d[0]]), nl(a_[d[-1]]),
                                                                  nl(sorted(b_[j] for j in d)[len(d) // 2])] for i, d in enumerate(deel_) if d]))
    ra, rb = rangen(a_), rangen(b_)
    afw = sorted(range(len(samen)), key=lambda i: rb[i] - ra[i] if r2 > 0 else rb[i] + ra[i])      # bij een dalend verband: allebei hoog of allebei laag
    rij = lambda i: [nx[samen[i]]["regio"], nl(a_[i]), nl(b_[i])]
    zeg("\nUitzonderingen op het patroon (vaak het verhaal):\n" + tabeltekst(["gebied", "1", "2"], [rij(i) for i in afw[:5] + afw[-5:]]))
    zeg("\nLET OP:\n  - Samenhang is geen oorzaak. Schrijf 'gaat samen met', niet 'komt door'.\n"
        "  - Dit gaat over gebieden, niet over mensen. Uit cijfers over een gebied volgt niet welke bewoners arm zijn.\n"
        "  - Kleine en grote gebieden tellen hier even zwaar mee.")
    uit = [{"regio_code": k, "regio": nx[k]["regio"], "waarde_1": a_[i], "waarde_2": b_[i]} for i, k in enumerate(samen)]
    pad = schrijf(uit, bestandsnaam(a.uit, "koppel", Path(a.een).stem, Path(a.twee).stem))
    logboek([f"{a.een} x {a.twee}: {len(samen)} gebieden, rangcorrelatie {r2:.2f}"])
    zeg(f"Gekoppelde rijen: {pad}")


# ---------------------------------------------------------------- beeld

PAGINA = """<!doctype html><html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titel}</title><style>body{{font:16px/1.45 system-ui,sans-serif;margin:0 auto;max-width:860px;padding:20px 16px;background:#fff;color:#1b2430}}
h1{{font-size:1.45rem;line-height:1.2;margin:0 0 .3rem}}p{{margin:.2rem 0 .9rem;color:#4b5766}}svg{{width:100%;height:auto;display:block}}
.bron{{font-size:.82rem;overflow-wrap:anywhere}}svg text{{font-family:inherit;fill:#1b2430}}path:hover{{stroke:#000;stroke-width:900}}</style></head>
<body><h1>{titel}</h1><p>{onder}</p>{svg}<p class="bron">{bron}</p></body></html>"""


def _bewaar(a, d, svg, soort):
    e = d[0]["eenheid"]
    per = list(dict.fromkeys(r["periode"] for r in d))
    vj = [p for p in per if any(r["voorlopig"] == "ja" for r in d if r["periode"] == p)]
    vl = f" * {' en '.join(vj)}: voorlopig cijfer." if vj else ""
    onder = f"{d[0]['maat']} ({e}), {per[0] if len(per) == 1 else per[0] + ' tot en met ' + per[-1]}.{vl}"
    pad = onderzoeksmap() / f"{schoon(Path(a.bestand).stem)}-{soort}.html"
    pad.write_text(PAGINA.format(titel=html.escape(a.titel or d[0]["maat"]), onder=html.escape(onder), svg=svg,
                                 bron=html.escape(d[0].get("bron") or "Bron: CBS")), encoding="utf-8")
    zeg(f"Gemaakt: {pad.resolve()}\nOpen het bestand in de browser. Lees de titel na: die moet precies zeggen wat het cijfer is.")


def cmd_kaart(a):
    d = _een_reeks(a.bestand)
    if d[0]["niveau"] != "gemeente":
        raise Stop("De kaart werkt met gemeenten. Haal eerst gegevens op met --regio gemeenten.")
    with gzip.open(DATA / "kaart_gemeenten.json.gz", "rt", encoding="utf-8") as f:
        kaart = json.load(f)
    w = {r["regio_code"]: r for r in d}
    mist = sorted(set(w) - set(kaart["vlakken"]))
    vals = sorted(r["waarde"] for r in d if r["waarde"] is not None)
    if len({*vals}) < 5:
        raise Stop("Minder dan 5 gemeenten met een cijfer: een kaart zegt dan niets.")
    grens = sorted({vals[min(len(vals) - 1, round(len(vals) * i / 5))] for i in range(1, 5)})
    kleur = ["#fde9d3", "#f9bf8f", "#ee8a5b", "#cb4f41", "#7f1d3a"]
    klasse = lambda v: sum(v >= g for g in grens)
    x0, y0, x1, y1 = kaart["kader"]
    deel = []
    for code, v in kaart["vlakken"].items():
        r = w.get(code)
        heeft = r and r["waarde"] is not None
        tip = f"{v['naam']}: " + (f"{nl(r['waarde'])} {r['eenheid']}" if heeft else "geen cijfer")
        deel.append(f'<path d="{v["pad"]}" fill="{kleur[klasse(r["waarde"])] if heeft else "#d5d9de"}" stroke="#fff" stroke-width="250"><title>{html.escape(tip)}</title></path>')
    b, h = x1 - x0, y1 - y0
    leg, onderg, dec = [], [vals[0]] + grens, decimalen(vals)
    for i, g in enumerate(onderg):
        tot = f"tot {nl(onderg[i + 1], dec)}" if i + 1 < len(onderg) else f"t/m {nl(vals[-1], dec)}"
        y = y0 + h * .05 + i * h * .036
        leg.append(f'<rect x="{x0}" y="{y:.0f}" width="{b * .04:.0f}" height="{h * .026:.0f}" fill="{kleur[i]}"/><text x="{x0 + b * .052:.0f}" y="{y + h * .021:.0f}" font-size="{h * .025:.0f}">{nl(g, dec)} {tot}</text>')
    y = y0 + h * .05 + len(onderg) * h * .036
    leg.append(f'<rect x="{x0}" y="{y:.0f}" width="{b * .04:.0f}" height="{h * .026:.0f}" fill="#d5d9de"/><text x="{x0 + b * .052:.0f}" y="{y + h * .021:.0f}" font-size="{h * .023:.0f}">geen cijfer</text>')
    svg = f'<svg viewBox="{x0} {y0} {b} {h}" role="img" aria-label="Kaart van Nederland per gemeente">{"".join(deel)}{"".join(leg)}</svg>'
    zeg(f"Op de kaart: {len(set(w) & set(kaart['vlakken']))} van {len(w)} gemeenten; grenzen van {kaart['jaar']}."
        + (f" LET OP, niet op de kaart: {', '.join(w[m]['regio'] for m in mist)}." if mist else ""))
    _bewaar(a, d, svg, "kaart")


def kortnaam(naam, n):
    naam = re.sub(r"\s*\((?:gemeente|PV)\)", "", naam).replace("Verkeersdeelname | ", "")
    naam = re.sub(r"^Nederland \| ", "", naam)
    return naam if len(naam) <= n else naam[:n - 1].rstrip() + "\u2026"


def cmd_grafiek(a):
    d = [r for r in lees(a.bestand)]
    if len({r["maat"] for r in d}) > 1:
        raise Stop("Dit bestand heeft meer kolommen (maten). Maak per grafiek een bestand met een maat.")
    vast = {"bron", "inwoners", "geschat_aantal", "regio_code", "regio", "niveau", "periode", "voorlopig", "maat", "waarde", "eenheid", "geen_cijfer_omdat"}
    extra = [k for k in d[0] if k not in vast and len({r[k] for r in d}) > 1]
    label = lambda r: " | ".join(([r["regio"]] if len({q["regio"] for q in d}) > 1 or not extra else []) + [r[k] for k in extra])
    per = list(dict.fromkeys(r["periode"] for r in d))
    vals = [r["waarde"] for r in d if r["waarde"] is not None]
    if not vals:
        raise Stop("Geen enkel cijfer om te tekenen.")
    s, kl = [], ["#7f1d3a", "#1f6f8b", "#d9822b", "#5b7f3a", "#6b5b95", "#444c56", "#b0413e", "#2a9d8f"]
    if len(per) > 1:
        namen = list(dict.fromkeys(label(r) for r in d))
        if len(namen) > 8:
            raise Stop(f"{len(namen)} lijnen in een grafiek is onleesbaar. Kies hooguit 8 regio's of groepen.")
        B, H, L, R, O, T = 640, 400, 46, 168, 40, 16
        streep = assen(min(0, min(vals)), max(0, max(vals)) or 1)
        laag, top, dec = streep[0], streep[-1], decimalen(vals)
        jr = [int(p) for p in per] if all(re.fullmatch(r"\d{4}", p) for p in per) else list(range(len(per)))    # een gat van zes jaar is zes keer zo breed
        X = lambda i: L + (B - L - R) * (jr[i] - jr[0]) / (jr[-1] - jr[0])
        Y = lambda v: T + (H - T - O) * (1 - (v - laag) / (top - laag))
        for v in streep:
            s.append(f'<line x1="{L}" x2="{B - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e3e7ec"/><text x="{L - 8}" y="{Y(v) + 5:.1f}" font-size="13" text-anchor="end">{nl(v, decimalen(streep))}</text>')
        for i, p in enumerate(per):
            if len(per) <= 8 or (len(per) - 1 - i) % math.ceil(len(per) / 8) == 0:
                ster = "*" if any(r["voorlopig"] == "ja" for r in d if r["periode"] == p) else ""
                s.append(f'<text x="{X(i):.1f}" y="{H - 14}" font-size="13" text-anchor="middle">{html.escape(p)}{ster}</text>')
        eind = []
        for n, naam in enumerate(namen):
            punt = {r["periode"]: r["waarde"] for r in d if label(r) == naam}
            stuk, lijn = [], []
            for i, p in enumerate(per):            # een gat blijft een gat
                if punt.get(p) is None:
                    lijn, stuk = [], stuk + ([lijn] if lijn else [])
                else:
                    lijn = lijn + [(X(i), Y(punt[p]))]
            for deel in stuk + ([lijn] if lijn else []):
                s.append(f'<polyline fill="none" stroke="{kl[n]}" stroke-width="3" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in deel)}"/>')
                s += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{kl[n]}"/>' for x, y in deel]
            laatste = [p for p in per if punt.get(p) is not None]
            if laatste:
                eind.append([Y(punt[laatste[-1]]), naam, punt[laatste[-1]], kl[n]])
        eind.sort()
        for i in range(1, len(eind)):
            eind[i][0] = max(eind[i][0], eind[i - 1][0] + 17)
        for y, naam, v, k in eind:
            s.append(f'<text x="{B - R + 10}" y="{y + 5:.1f}" font-size="13.5" style="fill:{k};font-weight:600">{html.escape(kortnaam(naam, 15))} {nl(v, dec)}</text>')
        svg = f'<svg viewBox="0 0 {B} {H}" role="img" aria-label="Lijngrafiek">{"".join(s)}</svg>'
    else:
        goed = sorted((r for r in d if r["waarde"] is not None), key=lambda r: -r["waarde"])
        rest = len(goed) - a.top
        if rest > 0:
            zeg(f"Alleen de hoogste {a.top} van {len(goed)} staan in de grafiek; zeg dat in de titel.")
        goed = goed[:a.top]
        L, B, h, dec = 205, 640, 28, decimalen(vals)
        nul, piek = min(0, min(r["waarde"] for r in goed)), max(0, max(r["waarde"] for r in goed))
        X = lambda v: L + (B - L - 70) * (v - nul) / ((piek - nul) or 1)
        for i, r in enumerate(goed):
            y, v = i * h + 6, r["waarde"]
            s.append(f'<text x="{L - 10}" y="{y + 16}" font-size="14" text-anchor="end">{html.escape(kortnaam(label(r), 27))}</text><rect x="{min(X(0), X(v)):.1f}" y="{y}" width="{abs(X(v) - X(0)):.1f}" height="{h - 7}" fill="#1f6f8b"/><text x="{max(X(0), X(v)) + 7:.1f}" y="{y + 16}" font-size="14">{nl(v, dec)}</text>')
        svg = f'<svg viewBox="0 0 {B} {len(goed) * h + 12}" role="img" aria-label="Staafgrafiek">{"".join(s)}</svg>'
    _bewaar(a, d, svg, "grafiek")


def main(argv=None):
    for stroom in (sys.stdout, sys.stderr):
        if hasattr(stroom, "reconfigure"):
            stroom.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="cbs.py", description="CBS-cijfers ophalen zonder de bekende fouten.")
    s = p.add_subparsers(dest="opdracht", metavar="opdracht")

    def nieuw(naam, functie, hulp):
        q = s.add_parser(naam, help=hulp)
        q.set_defaults(f=functie)
        return q

    nieuw("start", cmd_start, "test of alles werkt")
    q = nieuw("zoek", cmd_zoek, "zoek tabellen: zoek armoede kinderen")
    q.add_argument("woorden", nargs="+")
    q.add_argument("--ook-oud", action="store_true")
    q.add_argument("--max", type=int, default=15)
    q = nieuw("tabel", cmd_tabel, "uitleg, kenmerken en kolommen van een tabel")
    q.add_argument("tabel")
    q.add_argument("--toch", action="store_true")
    q.add_argument("--tekst", type=int, default=1500)
    q.add_argument("--kolom", help="toon alleen kolommen met dit woord")
    q = nieuw("codes", cmd_codes, "waarden van een kenmerk: codes 86453NED RegioS zwolle")
    q.add_argument("tabel")
    q.add_argument("dimensie")
    q.add_argument("zoek", nargs="*")
    q.add_argument("--toch", action="store_true")
    q = nieuw("profiel", cmd_profiel, "wat voor buurt is dit? naast gemeente en Nederland")
    q.add_argument("gebied", help="code of \"naam in gemeente\"")
    for naam, functie, hulp in (("haal", cmd_haal, "cijfers ophalen, rangschikken en opslaan"),
                                ("check", cmd_check, "controleer een cijfer uit je tekst")):
        q = nieuw(naam, functie, hulp)
        q.add_argument("tabel")
        q.add_argument("--meet", action="append", help="kolom (sleutel, nummer of woorden)")
        q.add_argument("--regio", action="append", help="nederland, provincies, gemeenten, 'gemeenten in Limburg', 'buurten in Zwolle', Vaals")
        q.add_argument("--periode", help="laatste, 2024, 2018-2025 of alles")
        q.add_argument("--kies", action="append", help="Kenmerk=waarde")
        q.add_argument("--toch", action="store_true", help="ook als de tabel is stopgezet")
        if naam == "haal":
            q.add_argument("--uit", help="naam van het csv-bestand")
            q.add_argument("--min-inwoners", type=int, default=500, help="grens voor de ranglijst van wijken en buurten")
        else:
            q.add_argument("--waarde", required=True, help="het cijfer uit je tekst, bijvoorbeeld 7,0")
    for naam, standaard, hulp in (("energie", "energiearm", "energiearmoede per gemeente, wijk of buurt (CBS-monitor)"),
                                  ("auto", "zonder_auto", "huishoudens zonder auto per gemeente, wijk of buurt")):
        q = nieuw(naam, cmd_meegeleverd, hulp)
        q.add_argument("--meet", default=standaard, help="een van: " + ", ".join(kennis()[naam]["maten"]))
        q.add_argument("--regio", action="append", help="mag vaker: nederland, gemeenten, 'gemeenten in Limburg', Heerlen, 'buurten in Heerlen'")
        q.add_argument("--periode", help="laatste, 2024, 2019-2024 of alles")
        if naam == "energie":
            q.add_argument("--eigendom", default="totaal", help="totaal, koop, 'huur (corporatie)', 'huur (overig)' of alle")
        q.add_argument("--uit", help="naam van het csv-bestand")
    q = nieuw("koppel", cmd_koppel, "twee csv's naast elkaar per gebied")
    q.add_argument("een")
    q.add_argument("twee")
    q.add_argument("--uit")
    q = nieuw("kaart", cmd_kaart, "kaart per gemeente van een csv")
    q.add_argument("bestand")
    q.add_argument("--titel")
    q = nieuw("grafiek", cmd_grafiek, "lijn- of staafgrafiek van een csv")
    q.add_argument("bestand")
    q.add_argument("--titel")
    q.add_argument("--top", type=int, default=15)
    nieuw("help", lambda a: p.print_help(), "deze uitleg")
    a = p.parse_args(argv)
    if not a.opdracht:
        p.print_help()
        return 0
    try:
        return a.f(a) or 0
    except Stop as e:
        zeg(f"STOP: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
