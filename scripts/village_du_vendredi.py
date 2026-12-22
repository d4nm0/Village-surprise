#!/usr/bin/env python3
"""Village du vendredi : tire un village de saison et l'envoie avec la météo du week-end.

Envoi (au moins un des deux, sinon le message est seulement affiché) :
  NTFY_TOPIC                       sujet ntfy (appli gratuite ntfy, sans compte)
  TELEGRAM_TOKEN + TELEGRAM_CHAT_ID bot Telegram
Réglages facultatifs :
  VDV_ORIGIN  "lat,lon" du point de départ      VDV_MAX_KM  distance max à vol d'oiseau (défaut 300)
  VDV_POP_MAX nombre d'habitants max (défaut 2000)  SITE_URL adresse du site (défaut : GitHub Pages du dépôt)
"""
import datetime, json, math, os, random, sys, urllib.request

# mêmes idées de saison que sur le site (critères de data/communes.json)
SAISONS = {
    (12, 1, 2): [("Sports d'hiver", ["ski"]), ("Raclette et fondue", ["fromage", "montagne"]), ("Châteaux au coin du feu", ["patrimoine"])],
    (3, 4, 5): [("Balade en forêt", ["foret", "riviere"]), ("Vignes en fleurs", ["vignes", "vin"]), ("Châteaux", ["patrimoine"])],
    (6, 7, 8): [("Plage", ["mer"]), ("Baignade au lac", ["lac"]), ("Fraîcheur en altitude", ["montagne", "lac"])],
    (9, 10, 11): [("Vendanges", ["vignes", "vin"]), ("Forêts d'automne", ["foret"]), ("Terroir et charcuterie", ["charcuterie"])],
}
WMO = [((0,), "soleil"), ((1, 2), "éclaircies"), ((3,), "ciel couvert"), ((45, 48), "brouillard"),
       ((51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82), "pluie"), ((71, 73, 75, 77, 85, 86), "neige"), ((95, 96, 99), "orages")]


def km(a1, o1, a2, o2):
    r = math.pi / 180
    x = math.sin((a2 - a1) * r / 2) ** 2 + math.cos(a1 * r) * math.cos(a2 * r) * math.sin((o2 - o1) * r / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def post_json(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def weekend_weather(la, lo):
    today = datetime.date.today()
    sat = today + datetime.timedelta((5 - today.weekday()) % 7)
    sun = sat + datetime.timedelta(1)
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&daily=weather_code,temperature_2m_max,"
           f"temperature_2m_min&timezone=Europe%2FParis&start_date={sat}&end_date={sun}")
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            d = json.load(r)["daily"]
    except Exception as e:
        print(f"météo indisponible ({e})", file=sys.stderr)
        return ""
    out = []
    for i, day in enumerate(("Samedi", "Dimanche")):
        txt = next((t for codes, t in WMO if d["weather_code"][i] in codes), "temps variable")
        out.append(f"{day} : {txt}, {round(d['temperature_2m_min'][i])} à {round(d['temperature_2m_max'][i])} °C")
    return "\n".join(out)


def main():
    d = json.load(open("data/communes.json", encoding="utf-8"))
    bit = {n: 1 << i for i, n in enumerate(d["crit"])}
    month = datetime.date.today().month
    idees = next(v for k, v in SAISONS.items() if month in k)
    pop_max = int(os.environ.get("VDV_POP_MAX") or 2000)
    origin = os.environ.get("VDV_ORIGIN")
    max_km = float(os.environ.get("VDV_MAX_KM") or 300)
    o = [float(x) for x in origin.split(",")] if origin else None

    for nom, crit in random.sample(idees, len(idees)):
        mask = sum(bit[c] for c in crit if c in bit)
        cand = [r for r in d["c"] if (r[6] & mask) == mask and r[4] < pop_max
                and ("montagne" not in crit or (r[5] or 0) >= 600)
                and (not o or km(o[0], o[1], r[2], r[3]) <= max_km)]
        if cand:
            break
    else:
        sys.exit("Aucun village ne correspond : élargis VDV_MAX_KM ou VDV_POP_MAX")

    code, commune, la, lo, pop, alt = random.choice(cand)[:6]
    repo = os.environ.get("GITHUB_REPOSITORY", "moi/Village-surprise")
    site = os.environ.get("SITE_URL") or f"https://{repo.split('/')[0].lower()}.github.io/{repo.split('/')[1]}/"
    lien = site.rstrip("/") + "/#" + code
    dist = f", à {round(km(o[0], o[1], la, lo))} km à vol d'oiseau" if o else ""
    titre = f"Village du vendredi : {commune}"
    texte = (f"Idée « {nom} » : {commune} ({code[:2]}), {pop} habitants, {alt} m d'altitude{dist}.\n"
             f"{weekend_weather(la, lo)}\n{lien}").replace("\n\n", "\n")
    print(titre + "\n" + texte)

    sent = False
    if os.environ.get("NTFY_TOPIC"):
        post_json("https://ntfy.sh/", {"topic": os.environ["NTFY_TOPIC"], "title": titre, "message": texte,
                                       "click": lien, "tags": ["house_with_garden"]})
        sent = True
    if os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        post_json(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
                  {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": f"{titre}\n{texte}"})
        sent = True
    if not sent:
        print("(aucun envoi : ajoute le secret NTFY_TOPIC ou TELEGRAM_TOKEN + TELEGRAM_CHAT_ID)")


if __name__ == "__main__":
    main()
