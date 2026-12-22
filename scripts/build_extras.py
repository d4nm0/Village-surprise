#!/usr/bin/env python3
"""Données complémentaires de Village surprise, à lancer après build_communes.py.

1. Spécialités locales (INAO) : data/terroir/<dép>.json + critères « fromage », « vin », « charcuterie »
   ajoutés à data/communes.json.
2. Monuments historiques (base Mérimée, ministère de la Culture) : data/mh/<lat>_<lon>.json,
   un fichier par carré de 0,5°.

Dépendances : pip install pyarrow
"""
import csv, io, json, os, re, sys, time, urllib.request
from collections import defaultdict

import pyarrow.parquet as pq

UA = {"User-Agent": "village-surprise/1.0 (GitHub Actions)"}
# jeux de données data.gouv.fr (identifiant, adresse de secours si l'API ne répond pas)
INAO = {
    "ao": ("aires-geographiques-des-aoc-aop",
           "https://static.data.gouv.fr/resources/aires-geographiques-des-aoc-aop/20251009-122320/2025-10-09-comagri-communes-aires-ao.csv"),
    "ig": ("aire-geographique-des-igp-et-des-ig",
           "https://static.data.gouv.fr/resources/aire-geographique-des-igp-et-des-ig/20251009-122625/2025-10-09-comagri-communes-aires-ig.csv"),
    "prod": ("aires-et-produits-aoc-aop-et-igp",
             "https://static.data.gouv.fr/resources/aires-et-produits-aoc-aop-et-igp/20251009-122906/2025-03-10-comagri-aires-produits.csv"),
}
MERIMEE_RID = "3a52af4a-f9da-4dcc-8110-b07774dfb3bc"  # Immeubles protégés au titre des MH (mis à jour chaque semaine)
MERIMEE_PARQUET = f"https://hydra.s3.rbx.io.cloud.ovh.net/parquet/{MERIMEE_RID}.parquet"
CELL = 0.5

FROMAGE = re.compile(r"fromage|beurre|cr[eè]me|tomm?e|bleu|brie|camembert|^comt[ée]$|morbier|munster|reblochon|roquefort|cantal|salers|laguiole|beaufort|abondance|[ée]poisses|langres|chaource|maroilles|livarot|neufch[aâ]tel|pont-l|ossau|brocciu|banon|p[ée]lardon|picodon|rocamadour|valen[cç]ay|selles-sur-cher|sainte-maure|chabichou|crottin|pouligny|m[aâ]connais|charolais|mothais|chevrotin|rigotte|nectaire|fourme|mont d.or|vacherin|emmental|raclette|gruy[èe]re|cancoillotte|soumaintrain|marcellin|brillat|tami[ée]|caillé|lait", re.I)
VIANDE = re.compile(r"pr[ée]s-sal[ée]s|mouton|jambon|saucisse|saucisson|porc|b(œ|oe)uf|agneau|veau|volaille|poulet|poularde|dinde|canard|chapon|foie gras|pintade|\boie|taureau|rillettes|andouille|boudin|p[aâ]t[ée]|coppa|lonzu|prisuttu|figatellu|lapin|fin gras|maine-anjou|bresse", re.I)
SPIRITUEUX = re.compile(r"eau-de-vie|calvados|cognac|armagnac|whisky|rhum|cidre|poir[ée]\b|pommeau|liqueur|\bmarc\b|\bfine\b|geni[èe]vre|pineau|floc|kirsch|pastis|absinthe|vermouth|ratafia|macvin|\bgin\b|cassis de", re.I)
CHARCUTERIE = re.compile(r"jambon|saucisse|saucisson|boudin|andouille|rillettes|\bp[aâ]t[ée]\b|coppa|lonzu|prisuttu|figatellu|foie gras", re.I)
AUTRE = re.compile(r"huile|olive|miel|noix|lentille|piment|pomme|poire|\bsel\b|ail\b|oignon|haricot|coco|ch[aâ]taigne|farine|foin|hu[iî]tre|moule|sardine|thon|caviar|asperge|fraise|cerise|abricot|pruneau|prune|melon|cl[ée]mentine|kiwi|\briz\b|lavande|safran|brioche|g[aâ]che|p[aâ]tes|choucroute|bergamote|nougat|calisson|berlingot|\bpain\b|bi[èe]re|carotte|endive|terre|framboise|myrtille|citron|figue|chasselas|ma[iï]s|mogette|pruneaux|poireau|chou|piments|anchois|coquille|crevette|truite|pommes|tomate|fruit|confiture|sucre|biscuit|madeleine|galette|cr[eê]pe|moutarde|vinaigre|cornichon|herbes|thym|tilleul|champignon|truffe", re.I)
VIN = re.compile(r"\b(blanc|rouge|ros[ée]|vin|mousseux|cr[ée]mant|primeur|nouveau|clairet|gris|moelleux|liquoreux|p[ée]tillant|vendanges|grains nobles|jaune|paille|doux naturel|effervescent|tranquille)\b", re.I)


def http(url, timeout=300):
    for t in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if t == 5:
                raise
            print(f"  … nouvelle tentative {url[:60]} ({e})", file=sys.stderr)
            time.sleep(5 * (t + 1))


def latest_csv(slug, fallback):
    try:
        d = json.loads(http(f"https://www.data.gouv.fr/api/1/datasets/{slug}/", timeout=30))
        url = next(r["url"] for r in d["resources"] if r["format"] == "csv")
    except Exception as e:
        print(f"  API data.gouv indisponible pour {slug} ({e}) : adresse de secours", file=sys.stderr)
        url = fallback
    raw = http(url)
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        txt = raw.decode("cp1252")
    return list(csv.DictReader(io.StringIO(txt), delimiter=";"))


def col(row, *names):
    for n in names:
        for k in row:
            if k.strip().lower().replace("é", "e") == n:
                return row[k]
    return ""


# appellations au nom ambigu (le seul produit porte le nom de l'aire)
OVERRIDE = {"Barèges-Gavarnie": "viande", "Kintoa": "viande", "Prés-salés de la baie de Somme": "viande",
            "Prés-salés du Mont-Saint-Michel": "viande", "Brousse du Rove": "fromage", "Chavignol": "fromage",
            "Cornouaille": "spiritueux", "Domfront": "spiritueux", "Pays d'Auge": "spiritueux",
            "Pays d'Auge Cambremer": "spiritueux", "Bois de Chartreuse": "autre", "Bois du Jura": "autre",
            "Béa du Roussillon": "autre", "Lucques du Languedoc": "autre"}


def category(aire, products, signe):
    if aire in OVERRIDE:
        return OVERRIDE[aire]
    txt = aire + " " + " ".join(products)
    if signe == "IG":  # l'IG européenne concerne les boissons spiritueuses
        return "spiritueux"
    if VIANDE.search(aire):
        return "viande"
    if SPIRITUEUX.search(txt):
        return "spiritueux"
    if FROMAGE.search(aire):
        return "fromage"
    if any(VIN.search(p) for p in products):
        return "vin"
    if AUTRE.search(aire):
        return "autre"
    if any(FROMAGE.search(p) for p in products):
        return "fromage"
    if any(VIANDE.search(p) for p in products):
        return "viande"
    # une AOC dont le seul produit porte le nom de l'aire (Pomerol, Chablis…) est un vin
    return "vin" if signe == "AOP" else "autre"


def build_terroir(communes_path):
    print("INAO : téléchargement…", flush=True)
    ao, ig, prod = (latest_csv(*INAO[k]) for k in ("ao", "ig", "prod"))
    products, signe = defaultdict(list), {}
    for r in prod:
        ida = col(r, "ida")
        products[ida].append(col(r, "produit"))
        s = (col(r, "signe ue") or col(r, "signe fr")).strip()
        if s:
            signe.setdefault(ida, s)
    aires = {}  # ida -> (nom, signe, catégorie)
    per_commune = defaultdict(set)
    for rows, default in ((ao, "AOP"), (ig, "IGP")):
        for r in rows:
            if col(r, "actual") not in ("", "1"):
                continue
            ida, ci, nom = col(r, "ida"), col(r, "ci"), col(r, "aire geographique").replace("\x92", "’").strip()
            if not ida or not ci or not nom:
                continue
            if ida not in aires:
                s = signe.get(ida) or default
                s = "AOP" if s.startswith(("AOP", "AOC")) else ("IGP" if s.startswith("IGP") else s.split()[0])
                aires[ida] = (nom, s, category(nom, products.get(ida, []), s))
            per_commune[ci.zfill(5)].add(ida)

    by_dep = defaultdict(dict)
    flags = {}
    for ci, idas in per_commune.items():
        names = sorted({aires[i] for i in idas}, key=lambda a: a[0])
        # on retire les déclinaisons (« Val de Loire Loiret » quand « Val de Loire » est déjà là)
        keep = [a for a in names if not any(b is not a and a[0].lower().startswith(b[0].lower() + " ") for b in names)]
        by_dep[ci[:2]][ci] = keep
        flags[ci] = {"fromage": any(a[2] == "fromage" and a[1] == "AOP" for a in keep),
                     "vin": any(a[2] == "vin" and a[1] == "AOP" for a in keep),
                     "charcuterie": any(CHARCUTERIE.search(a[0]) for a in keep)}
    os.makedirs("data/terroir", exist_ok=True)
    for dep, rows in by_dep.items():
        idx, table = {}, []
        out = {}
        for ci, lst in rows.items():
            out[ci] = []
            for a in lst:
                if a not in idx:
                    idx[a] = len(table)
                    table.append(list(a))
                out[ci].append(idx[a])
        with open(f"data/terroir/{dep}.json", "w", encoding="utf-8") as f:
            json.dump({"a": table, "c": out}, f, ensure_ascii=False, separators=(",", ":"))

    d = json.load(open(communes_path, encoding="utf-8"))
    for k in ("fromage", "vin", "charcuterie"):
        if k not in d["crit"]:
            d["crit"].append(k)
    bit = {k: 1 << d["crit"].index(k) for k in ("fromage", "vin", "charcuterie")}
    n = defaultdict(int)
    for r in d["c"]:
        f = flags.get(r[0], {})
        for k, b in bit.items():
            r[6] = (r[6] | b) if f.get(k) else (r[6] & ~b)
            n[k] += bool(f.get(k))
    d["terroir"] = time.strftime("%Y-%m-%d")
    with open(communes_path, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"INAO : {len(aires)} appellations, {len(per_commune)} communes, {dict(n)}", flush=True)


def build_mh():
    print("Mérimée : téléchargement…", flush=True)
    raw = http(MERIMEE_PARQUET)
    cols = ["Reference", "Titre_editorial_de_la_notice", "coordonnees_au_format_WGS84", "Typologie_de_la_protection",
            "Format_abrege_du_siecle_de_construction", "Denomination_de_l_edifice", "COG_Insee_lors_de_la_protection"]
    rows = pq.read_table(io.BytesIO(raw), columns=cols).to_pylist()
    cells = defaultdict(list)
    for r in rows:
        c = r["coordonnees_au_format_WGS84"]
        if not c or not r["Titre_editorial_de_la_notice"]:
            continue
        try:
            la, lo = (float(x) for x in c.split(","))
        except ValueError:
            continue
        if not (41 < la < 51.5 and -5.5 < lo < 10):
            continue
        prot = r["Typologie_de_la_protection"] or ""
        cells[(int(la // CELL), int(lo // CELL))].append([
            round(la, 5), round(lo, 5), r["Titre_editorial_de_la_notice"], r["Format_abrege_du_siecle_de_construction"] or "",
            "C" if "classé" in prot else "I", r["Reference"], (r["Denomination_de_l_edifice"] or "").split(";")[0]])
    os.makedirs("data/mh", exist_ok=True)
    for f in os.listdir("data/mh"):
        os.remove(os.path.join("data/mh", f))
    for (a, o), lst in cells.items():
        with open(f"data/mh/{a}_{o}.json", "w", encoding="utf-8") as f:
            json.dump(lst, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Mérimée : {sum(map(len, cells.values()))} monuments dans {len(cells)} carrés", flush=True)


if __name__ == "__main__":
    build_terroir("data/communes.json")
    build_mh()
