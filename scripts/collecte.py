"""Lit les agendas publics et écrit site/events.json. Bibliothèque standard seulement."""
import datetime as dt, html, json, re, sys, time, unicodedata, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
AGENT = "sorties-nice (+https://github.com/UXProductDesignerAI/sorties-nice)"
JOURS = 120  # horizon gardé
MINIMUM_VILLE = 100  # en dessous, on considère que la lecture de nice.fr a échoué
EN_LIGNE = "https://uxproductdesignerai.github.io/sorties-nice/events.json"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()

def lire(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for essai in (1, 2, 3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if essai == 3:
                raise
            time.sleep(5 * essai)

def texte(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())

def premier(motif, s):
    m = re.search(motif, s, re.S)
    return texte(m.group(1)) if m else ""

def plat(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9]+", "", s)

def jours(debut, fin):
    a = dt.date.fromisoformat(debut)
    b = dt.date.fromisoformat(fin or debut)
    if b <= a:
        return [debut]
    return [str(a + dt.timedelta(i)) for i in range(min((b - a).days + 1, 366))]

TYPES = [("Cinéma", "cinema|projection|film"), ("Concert", "concert|recital|musique"),
         ("Spectacle", "spectacle|theatre|ballet|danse|opera|humour|cirque|performance|conte"),
         ("Exposition", "exposition"), ("Visite", "visite"), ("Atelier", "atelier|stage"),
         ("Soirée", "soiree|bal\\b|djset")]

def famille(slugs):
    s = " ".join(slugs)
    for nom, motif in TYPES:
        if re.search(motif, s):
            return nom
    return "Animation"

def evenement(**k):
    return {c: v for c, v in k.items() if v}

# ---------- Ville de Nice ----------

def page_ville(s):
    for art in re.findall(r'<article id="event-\d+".*?</article>', s, re.S):
        classes = re.search(r'class="([^"]*)"', art).group(1).split()
        if "audience-pass-senior-55" in classes:
            continue
        nom = premier(r'itemprop="name">(.*?)</h2>', art)
        debut = premier(r'itemprop="startDate"\s+content="([\d-]+)"', art) or \
                premier(r'<meta itemprop="startDate" content="([\d-]+)"', art)
        if not nom or not debut:
            continue
        fin = premier(r'itemprop="endDate"\s+content="([\d-]+)"', art)
        h = premier(r'itemprop="startTime" content="(\d\d:\d\d)', art)
        hf = premier(r'itemprop="endTime" content="(\d\d:\d\d)', art)
        if h == "00:00":
            h = ""
        if h and hf and hf not in ("00:00", h):
            h = f"{h}-{hf}"
        aud = {c[9:] for c in classes if c.startswith("audience-")}
        pub = ""
        if aud and not aud & {"adulte", "adolescent"} and "enfant" in aud:
            pub = "Parents et enfants" if "parent" in aud else "Enfants"
        elif aud == {"adulte"}:
            pub = "Adultes"
        badges = [texte(b) for b in re.findall(r'class="alert--badge[^"]*">(.*?)</li>', art, re.S)]
        statut = next((b for b in badges if re.search("Complet|Annul|Report", b, re.I)), "")
        bloc = art.split('class="event--action"')
        liens = re.findall(r'<a [^>]*href="(https?://[^"]+)"', bloc[1]) if len(bloc) > 1 else []
        desc = [texte(p) for p in re.findall(r"<p>(.*?)</p>", art, re.S)]
        desc = " ".join(p for p in desc if p)
        if len(desc) > 500:
            desc = desc[:500].rsplit(" ", 1)[0] + "…"
        rue = premier(r'itemprop="streetAddress" content="([^"]*)"', art)
        cp = premier(r'itemprop="postalCode" content="([^"]*)"', art)
        lieu = premier(r'itemprop="name">((?:(?!</span>).)*)</span>', art.split('event--place')[-1])
        yield evenement(
            n=nom, ty=famille([c[11:] for c in classes if c.startswith("event_type-")]),
            d=jours(debut, fin), h=[h] if h else [], l=lieu,
            ad=f"{rue}, {cp} Nice" if rue and cp and rue != lieu else "",
            age=premier(r'audience--item"><span[^>]*>([^<]*\d[^<]*)</span>', art),
            pub=pub, st=statut, free=1 if "Gratuit" in badges else 0,
            x=desc, u=html.unescape(liens[0]) if liens else "", src="Ville de Nice")

def ville(limite):
    for n in range(1, 101):
        url = "https://www.nice.fr/agenda/" + (f"page/{n}/" if n > 1 else "")
        lot = list(page_ville(lire(url)))
        if not lot:
            return
        yield from lot
        if min(e["d"][0] for e in lot) > limite:
            return
        time.sleep(1)

# ---------- Le 109 (et Frigo 16) ----------

def page_109(s):
    for art in re.findall(r'<article class="bloc-event.*?</article>', s, re.S):
        nom = premier(r'<h1 itemprop="name">(.*?)</h1>', art)
        a = re.search(r'itemprop="startDate" datetime="([\d-]+)T(\d\d:\d\d)', art)
        if not nom or not a:
            continue
        fin = premier(r'itemprop="endDate" datetime="([\d-]+)', art)
        d = jours(a.group(1), fin)
        if len(d) > 4:  # expositions et résidences de plusieurs semaines
            continue
        lieu = premier(r'itemprop="location".*?itemprop="name">(.*?)</span>', art) or "Le 109"
        h = "" if a.group(2) == "00:00" else a.group(2)
        nuit = "Frigo" in lieu and (not h or h >= "18:00")
        prix = premier(r'itemprop="offers" content="([^"]*)"', art)
        yield evenement(
            n=nom, ty="Soirée" if nuit else "Animation", d=d, h=[h] if h else [], l=lieu,
            ad="89 route de Turin, 06300 Nice", p=prix, free=1 if re.search("libre|gratuit", prix, re.I) else 0,
            eve=1 if nuit and not h else 0, adult=1 if nuit else 0,
            u="https://le109.nice.fr" + premier(r'<a href="(/programmation/[^"]+)"', art), src="Le 109")

# ---------- Panda Events ----------

LIEUX_PANDA = {"Nice": "frigo|109|nikaia|linoventura|stockfish|grandehalle|nice|theatredeverdure",
               "Antibes": "antibes|antheа|anthea|juanlespins", "Cannes": "cannes",
               "Villeneuve-Loubet": "villeneuveloubet"}

def page_panda(s):
    for bloc in re.split(r'<div class="jet-listing-grid__item ', s)[1:]:
        nom = premier(r'<h1 class="elementor-heading-title[^"]*">(.*?)</h1>', bloc)
        champs = [texte(c) for c in re.findall(r'jet-listing-dynamic-field__content"\s*>(.*?)</(?:h2|div)>', bloc, re.S)]
        m = next((re.match(r"(\d{1,2}) (\w+),? (\d{4})", c) for c in champs
                  if re.match(r"\d{1,2} \w+,? \d{4}", c)), None)
        if not nom or not m or m.group(2).lower() not in MOIS:
            continue
        jour = str(dt.date(int(m.group(3)), MOIS.index(m.group(2).lower()) + 1, int(m.group(1))))
        autres = [c for c in champs if not re.match(r"\d", c)]
        lieu = next((c for c in autres if "€" not in c and not re.search("gratuit|partir", c, re.I)), "")
        commune = next((v for v, motif in LIEUX_PANDA.items() if re.search(motif, plat(lieu))), "")
        if not commune:
            print(f"  Panda, lieu inconnu, ignoré : {nom} / {lieu}", file=sys.stderr)
            continue
        prix = next((c for c in champs if "€" in c or re.search("gratuit", c, re.I)), "")
        yield evenement(
            n=nom, ty="Soirée" if "Frigo" in lieu else "Concert", d=[jour], h=[], eve=1, adult=1,
            l=lieu, c=commune, p=prix.capitalize() if prix else "",
            free=1 if re.search("gratuit", prix, re.I) else 0,
            u=premier(r'data-url="([^"]+)"', bloc), src="Panda Events")

# ---------- Mama Shelter ----------

def page_mama(s):
    for bloc in s.split('<li class="o-events__item">')[1:]:
        nom = premier(r'<h3 class="m-event__title[^"]*">(.*?)</h3>', bloc)
        premier_jour = premier(r'<time datetime="(\d{4}-\d\d-\d\d)T', bloc)
        if not nom or not premier_jour or re.search("kids|enfant", nom, re.I):
            continue
        suite = premier(r'class="m-event__multidate">(.*?)</span>', bloc)
        d = [premier_jour] + [f"{a}-{m}-{j}" for j, m, a in re.findall(r"(\d\d)/(\d\d)/(\d{4})", suite)]
        heures = re.findall(r"(\d{1,2})h(\d\d)", premier(r'class="m-event__infos__hours"[^>]*>(.*?)</time>', bloc))
        h = "-".join(f"{int(a):02}:{b}" for a, b in heures[:2])
        genre = plat(" ".join(re.findall(r"<span>(.*?)</span>", bloc, re.S)))
        if "brunch" in plat(nom):
            ty = "Animation"
        elif "djset" in genre:
            ty = "Soirée"
        elif "live" in genre or "concert" in genre:
            ty = "Concert"
        else:
            ty = "Soirée"
        yield evenement(n=nom, ty=ty, d=sorted(set(d)), h=[h] if h else [], adult=1, l="Mama Shelter Nice",
                        ad="21 boulevard de Riquier, 06300 Nice",
                        u="https://fr.mamashelter.com/nice/agenda/", src="Mama Shelter")

# ---------- Palais Nikaïa (Ville de Nice) ----------

def casse(nom):
    """« ONE NIGHT OF QUEEN » devient « One Night Of Queen »."""
    return re.sub(r"[^\W\d_]+", lambda m: m.group().capitalize(), nom) if nom.isupper() else nom

def page_nikaia(s):
    for art in re.findall(r'<article class="bloc-event.*?</article>', s, re.S):
        nom = casse(premier(r'<h1 itemprop="name">(.*?)</h1>', art))
        a = re.search(r'itemprop="startDate" datetime="([\d-]+)(?:T(\d\d:\d\d))?', art)
        if not nom or not a:
            continue
        h = a.group(2) if a.group(2) not in (None, "00:00") else ""
        fin = premier(r'itemprop="endDate" datetime="([\d-]+)', art)
        prix = premier(r'itemprop="offers" content="([^"\n]*)', art)
        yield evenement(
            n=nom, ty="Spectacle", d=jours(a.group(1), fin), h=[h] if h else [], l="Palais Nikaïa",
            ad="163 boulevard du Mercantour, 06200 Nice", p=prix if re.search(r"\d", prix) else "",
            eve=0 if h else 1, src="Palais Nikaïa",
            u="https://www.nikaia.fr" + premier(r'<a href="(/programmation/[^"]+)"', art))

def nikaia():
    vus = set()
    for n in range(1, 21):
        lot = [e for e in page_nikaia(lire(f"https://www.nikaia.fr/programmation?page_programmation={n}"))
               if (e["u"], e["d"][0]) not in vus]
        if not lot:
            return
        vus |= {(e["u"], e["d"][0]) for e in lot}
        yield from lot
        time.sleep(1)

# ---------- Scènes du Sud, salle par salle ----------

SALLES = {"altherax-music-nice": ("Altherax", "105 route de Canta Galet, 06200 Nice"),
          "palais-de-la-mediterranee-nice": ("Palais de la Méditerranée", "13 promenade des Anglais, 06000 Nice"),
          "stade-allianz-riviera-nice": ("Allianz Riviera", "Boulevard des Jardiniers, 06200 Nice")}

def page_scenes(s, lieu, adresse):
    for art in re.findall(r'<article class="card".*?</article>', s, re.S):
        nom = premier(r'itemprop="name">(.*?)</div>', art)
        debut = premier(r'itemprop="startDate" content="(\d{4}-\d\d-\d\d)', art)
        if not nom or not debut or "EventCancelled" in art:
            continue
        h = premier(r'itemprop="startDate" content="[\d-]+T(\d\d:\d\d)', art)
        h = "" if h == "00:00" else h
        fin = premier(r'itemprop="endDate" content="(\d{4}-\d\d-\d\d)', art)
        d = jours(debut, fin)
        if len(d) > 4:
            continue
        genre = premier(r'class="card-category">(.*?)</div>', art)
        nom = re.sub(r"^Concerts? (?:de |d['’])", "", nom)
        yield evenement(
            n=nom, ty=famille([plat(genre)]), d=d, h=[h] if h else [], l=lieu, ad=adresse,
            p=re.sub(r"^(?=\d)", "Dès ", premier(r'class="card-price">(.*?)</div>', art)), eve=0 if h else 1,
            u=premier(r'itemprop="url" content="([^"]+)"', art), src="Scènes du Sud")

def scenes():
    for slug, (lieu, adresse) in SALLES.items():
        yield from page_scenes(lire(f"https://scenesdusud.fr/salle/{slug}"), lieu, adresse)
        time.sleep(1)

# ---------- assemblage ----------

VIDES = set("theatre palais salle stade concert spectacle festival soiree nice avec dans pour".split())

def mots(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return {m for m in re.findall(r"[a-z0-9]+", s) if len(m) > 2 and m not in VIDES}

def memes(a, b):
    """Même sortie annoncée par deux sources : même salle et noms très proches."""
    if not mots(a.get("l", "")) & mots(b.get("l", "")):
        return False
    x, y = mots(a["n"]), mots(b["n"])
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= 0.75

def assembler(listes, aujourdhui, limite):
    """Une ligne par (nom, lieu, jour), les horaires du jour réunis. La première source gagne."""
    vus, par_jour, retenus = {}, {}, {}
    for liste in listes:
        deja = set(vus)
        avant = {j: list(l) for j, l in retenus.items()}
        for e in liste:
            for jour in e["d"]:
                if not aujourdhui <= jour <= limite:
                    continue
                cle = (plat(e["n"]), jour)
                if cle in deja:  # déjà donné par une source prioritaire
                    continue
                if any(memes(e, autre) for autre in avant.get(jour, [])):
                    continue
                vus[cle] = True
                retenus.setdefault(jour, []).append(e)
                k = cle + (plat(e.get("l", "")),)
                if k not in par_jour:
                    par_jour[k] = {**e, "d": [jour], "h": list(e.get("h", []))}
                else:
                    par_jour[k]["h"] = sorted(set(par_jour[k]["h"] + e.get("h", [])))
    groupes = {}
    for e in par_jour.values():
        k = json.dumps({c: v for c, v in e.items() if c not in ("d", "u")}, sort_keys=True)
        if k in groupes:
            groupes[k]["d"] = sorted(set(groupes[k]["d"] + e["d"]))
        else:
            groupes[k] = e
    return sorted(groupes.values(), key=lambda e: (e["d"][0], e["h"][:1], e["n"]))

def derniers_connus(nom):
    """Événements de cette source dans la version en ligne, quand son site ne répond pas."""
    try:
        return [e for e in json.loads(lire(EN_LIGNE))["ev"] if e.get("src") == nom]
    except Exception as err:
        print(f"::warning::version en ligne illisible : {err}")
        return []

def main():
    maintenant = dt.datetime.now(ZoneInfo("Europe/Paris"))
    auj, limite = str(maintenant.date()), str(maintenant.date() + dt.timedelta(JOURS))
    v = list(ville(limite))
    print(f"Ville de Nice : {len(v)}")
    if len(v) < MINIMUM_VILLE:
        sys.exit("Trop peu d'événements de la Ville : la version en ligne est conservée.")
    listes, absentes = [v], []

    def ajouter(nom, lecture):
        try:
            lot = list(lecture())
        except Exception as err:
            print(f"::warning::{nom} illisible : {err}")
            lot = []
        print(f"{nom} : {len(lot)}")
        if not lot:
            print(f"::warning::{nom} : aucun événement lu")
            absentes.append(nom)
            lot = derniers_connus(nom)
            print(f"  repris de la version en ligne : {len(lot)}")
        listes.append(lot)

    ajouter("Le 109", lambda: page_109(lire("https://le109.nice.fr/")))
    ajouter("Panda Events", lambda: page_panda(lire("https://www.panda-events.com/agenda/")))
    ajouter("Mama Shelter", lambda: page_mama(lire("https://fr.mamashelter.com/nice/agenda/")))
    ajouter("Palais Nikaïa", nikaia)
    listes.append(json.loads((RACINE / "scripts/manuel.json").read_text("utf-8")))
    ajouter("Scènes du Sud", scenes)
    ev = assembler(listes, auj, limite)
    (RACINE / "site/events.json").write_text(
        json.dumps({"maj": maintenant.isoformat(timespec="minutes"), "absentes": absentes, "ev": ev},
                   ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"Écrits : {len(ev)}")
    for salle in ("Stockfish", "Altherax", "Mama", "109", "Frigo", "Nikaïa", "Dix-Huit", "Allianz"):
        print(f"  {salle} : {sum(salle.lower() in e.get('l', '').lower() for e in ev)}")

if __name__ == "__main__":
    main()
