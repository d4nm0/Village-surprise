#!/usr/bin/env python3
"""Pré-calcule, pour chaque commune (point de référence : la mairie) de France métropolitaine, les critères de Village surprise.

Sortie : data/communes.json
  {"date": "AAAA-MM-JJ", "crit": [noms des bits], "c": [[code, nom, lat, lon, population, altitude, bits], ...]}

Sources : geo.api.gouv.fr (communes), IGN Géoplateforme (altitudes), OpenStreetMap via Overpass (paysages).
Dépendances : pip install shapely
Usage : python scripts/build_communes.py [--deps 45,29] [--out data/communes.json]
"""
import argparse, datetime, json, math, sys, time, urllib.parse, urllib.request

from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree

UA = {"User-Agent": "village-surprise/1.0 (GitHub Actions; pré-calcul mensuel)"}
OVERPASS = ["https://overpass.openstreetmap.fr/api/interpreter", "https://overpass-api.de/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
DEPS = [f"{i:02d}" for i in range(1, 96) if i != 20] + ["2A", "2B"]
COAST = set("06 11 13 14 17 22 29 2A 2B 30 33 34 35 40 44 50 56 59 62 64 66 76 80 83 85".split())

# bit, nom, distance max en mètres
CRIT = [
    ("mer", 3000), ("mer15", 15000), ("foret", 2000), ("lac", 5000), ("riviere", 2000),
    ("patrimoine", 3000), ("ski", 15000), ("vignes", 2000), ("gare", 5000),
]
BIT = {n: 1 << i for i, (n, _) in enumerate(CRIT)}
DIST = dict(CRIT)
MARGIN = 0.25  # degrés autour des communes du département (≈ 20 km)


def http(url, data=None, headers=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_json(url, tries=8, **kw):
    for t in range(tries):
        try:
            return json.loads(http(url, **kw))
        except Exception as e:
            if t == tries - 1:
                raise
            print(f"  … nouvelle tentative ({e})", file=sys.stderr)
            time.sleep(5 * (t + 1))


def overpass(q):
    last = None
    for t in range(6):
        url = OVERPASS[t % len(OVERPASS)]
        try:
            d = json.loads(http(url, data=urllib.parse.urlencode({"data": q}).encode(), timeout=400))
            if "elements" not in d or "runtime error" in (d.get("remark") or ""):
                raise RuntimeError(d.get("remark") or "réponse invalide")
            return d["elements"]
        except Exception as e:
            last = e
            print(f"  … Overpass {url.split('/')[2]} : {str(e)[:120]}", file=sys.stderr)
            time.sleep(10 * (t + 1))
    raise RuntimeError(f"Overpass indisponible : {last}")


def altitudes(pts):
    out = []
    for i in range(0, len(pts), 250):
        chunk = pts[i:i + 250]
        body = json.dumps({"lon": "|".join(f"{p[1]:.5f}" for p in chunk), "lat": "|".join(f"{p[0]:.5f}" for p in chunk),
                           "resource": "ign_rge_alti_wld", "zonly": "true"}).encode()
        d = get_json("https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json", data=body,
                     headers={"Content-Type": "application/json"})
        out += d["elevations"]
    return out


def build_dep(dep):
    communes = [c for c in get_json(f"https://geo.api.gouv.fr/departements/{dep}/communes?fields=nom,code,centre,mairie,population")
                if c.get("mairie") or c.get("centre")]
    for c in communes:  # le point de référence est la mairie (le village), à défaut le centre du territoire
        c["pt"] = (c.get("mairie") or c["centre"])["coordinates"]
    lats = [c["pt"][1] for c in communes]
    lons = [c["pt"][0] for c in communes]
    s, n, w, e = min(lats) - MARGIN, max(lats) + MARGIN, min(lons) - MARGIN * 1.4, max(lons) + MARGIN * 1.4
    lat0 = (s + n) / 2
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110574

    def xy(lo, la):
        return ((lo - w) * kx, (la - s) * ky)

    bb = f"[bbox:{s:.4f},{w:.4f},{n:.4f},{e:.4f}]"
    lines = overpass(f"""[out:json][timeout:360]{bb};
(
 {'way["natural"="coastline"];' if dep in COAST else ''}
 way["waterway"="river"]["name"];
 way["natural"="water"]["water"~"^(lake|reservoir|lagoon)$"]["name"];
 way["landuse"="forest"]["name"];
 way["natural"="wood"]["name"];
);
out tags geom qt;
(
 relation["landuse"="forest"]["name"];
 relation["natural"="wood"]["name"];
 relation["natural"="water"]["water"~"^(lake|reservoir|lagoon)$"]["name"];
 nwr["landuse"="winter_sports"];
);
out tags bb qt;""")
    points = overpass(f"""[out:json][timeout:360]{bb};
(
 nwr["historic"~"^(castle|fort|abbey|monastery|city_gate)$"]["name"]["heritage"];
 nwr["historic"~"^(castle|fort|abbey|monastery|city_gate)$"]["name"]["wikidata"];
 nwr["historic"="ruins"]["ruins"~"^(castle|fort|abbey|monastery)$"]["name"]["wikidata"];
 nwr["railway"="station"]["station"!~"subway|light_rail|funicular|miniature"]["usage"!="tourism"];
 way["landuse"="vineyard"];
);
out tags center qt;""")

    geoms = {k: [] for k in BIT}
    for el in lines + points:
        t = el.get("tags", {})
        if t.get("natural") == "coastline":
            k = "mer"
        elif t.get("waterway") == "river":
            k = "riviere"
        elif t.get("natural") == "water":
            k = "lac"
        elif t.get("landuse") == "forest" or t.get("natural") == "wood":
            k = "foret"
        elif t.get("landuse") == "winter_sports":
            k = "ski"
        elif "historic" in t:
            k = "patrimoine"
        elif t.get("railway") == "station":
            k = "gare"
        elif t.get("landuse") == "vineyard":
            k = "vignes"
        else:
            continue
        g = None
        if "geometry" in el and len(el["geometry"]) >= 2:
            pts = [xy(p["lon"], p["lat"]) for p in el["geometry"] if p]
            closed = len(pts) >= 4 and pts[0] == pts[-1]
            g = Polygon(pts) if closed and k in ("lac", "foret") else LineString(pts)
            if not g.is_valid:
                g = g.buffer(0) if isinstance(g, Polygon) else g
        elif "bounds" in el:
            b = el["bounds"]
            x1, y1 = xy(b["minlon"], b["minlat"])
            x2, y2 = xy(b["maxlon"], b["maxlat"])
            g = box(x1, y1, x2, y2)
        elif "center" in el or "lat" in el:
            c = el.get("center", el)
            g = Point(xy(c["lon"], c["lat"]))
        if g is not None and not g.is_empty:
            geoms[k].append(g)
    geoms["mer15"] = geoms["mer"]

    trees = {k: STRtree(v) for k, v in geoms.items() if v}
    alts = altitudes([(c["pt"][1], c["pt"][0]) for c in communes])
    rows = []
    for c, alt in zip(communes, alts):
        lo, la = c["pt"]
        p = Point(xy(lo, la))
        bits = 0
        for k, tree in trees.items():
            dmax = DIST[k]
            idx = tree.query(p.buffer(dmax))
            if k == "vignes":  # un vrai vignoble : au moins 5 parcelles autour
                if sum(1 for i in idx if tree.geometries[i].distance(p) <= dmax) >= 5:
                    bits |= BIT[k]
            elif any(tree.geometries[i].distance(p) <= dmax for i in idx):
                bits |= BIT[k]
        rows.append([c["code"], c["nom"], round(la, 4), round(lo, 4), c.get("population") or 0,
                     round(alt) if alt is not None and alt > -100 else None, bits])
    return rows, {k: len(v) for k, v in geoms.items()}


def dep_of(code):
    return code[:2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deps", help="liste de départements, ex. 45,29 (par défaut : tous)")
    ap.add_argument("--out", default="data/communes.json")
    a = ap.parse_args()
    deps = a.deps.split(",") if a.deps else DEPS
    try:
        old = json.load(open(a.out, encoding="utf-8"))["c"]
    except Exception:
        old = []
    # départements non recalculés (option --deps) : on garde leurs lignes actuelles
    rows, failed = [x for x in old if dep_of(x[0]) not in deps], []
    for i, d in enumerate(deps, 1):
        t = time.time()
        try:
            r, stats = build_dep(d)
        except Exception as e:
            r = [x for x in old if dep_of(x[0]) == d]
            failed.append(d)
            stats = f"ÉCHEC ({e}) : {len(r)} communes reprises de l'ancien fichier"
        rows += r
        print(f"[{i}/{len(deps)}] {d} : {len(r)} communes, {round(time.time() - t)} s, {stats}", flush=True)
        time.sleep(2)
    if len(failed) > len(deps) // 4:
        sys.exit(f"Trop d'échecs ({', '.join(failed)}) : fichier non modifié")
    rows.sort(key=lambda x: x[0])
    out = {"date": datetime.date.today().isoformat(), "crit": [n for n, _ in CRIT], "c": rows}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(rows)} communes écrites dans {a.out}")


if __name__ == "__main__":
    main()
