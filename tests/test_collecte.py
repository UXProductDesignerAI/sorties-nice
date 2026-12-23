import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import collecte as c

VILLE = '''<article id="event-1" class="event--block audience-adulte event_type-concert">
<h2 class="h3" itemprop="name">Concert d&#8217;essai</h2><ul><li class="alert--badge alert-info">Gratuit</li></ul>
<li class="meta--item event--place"><span itemprop="name">Salle A</span></li>
<meta itemprop="startDate" content="2027-01-09"><meta itemprop="startTime" content="19:00:00">
</article>'''

MAMA = '''<li class="o-events__item"><h3 class="m-event__title a">Nico</h3>
<time datetime="2026-12-26T20:30:00+00:00">26/12/2026</time>
<span class="m-event__multidate">De retour le 09/01/2027</span><span>Dj set</span>
<time class="m-event__infos__hours" datetime="">de 20h30 à 00h30</time></li>'''

NIKAIA = '''<article class="bloc-event" itemscope><a href="/programmation/one-night"><img></a>
<h1 itemprop="name">ONE NIGHT OF QUEEN</h1><meta itemprop="offers" content="De 49 à 82€

Contact"><time itemprop="startDate" datetime="2027-01-09T20:30">samedi</time></article>'''

SCENES = '''<article class="card" data-genre="concert"><div class="card-category">Concert</div>
<div class="card-price">12€</div><div class="card-title" itemprop="name">Concert d'ATHAMAY</div>
<meta itemprop="startDate" content="2027-01-09"><meta itemprop="endDate" content="2027-01-09">
<meta itemprop="url" content="https://scenesdusud.fr/spectacle/x"></article>'''

class Collecte(unittest.TestCase):
    def test_ville(self):
        e = next(c.page_ville(VILLE))
        self.assertEqual((e["n"], e["ty"], e["h"], e["free"], e["l"]),
                         ("Concert d’essai", "Concert", ["19:00"], 1, "Salle A"))

    def test_mama(self):
        e = next(c.page_mama(MAMA))
        self.assertEqual((e["d"], e["ty"], e["h"]),
                         (["2026-12-26", "2027-01-09"], "Soirée", ["20:30-00:30"]))

    def test_nikaia(self):
        e = next(c.page_nikaia(NIKAIA))
        self.assertEqual((e["n"], e["d"], e["h"], e["p"]),
                         ("One Night Of Queen", ["2027-01-09"], ["20:30"], "De 49 à 82€"))

    def test_scenes_du_sud(self):
        e = next(c.page_scenes(SCENES, "Altherax", "Nice"))
        self.assertEqual((e["n"], e["ty"], e["l"], e["p"], e["eve"]), ("ATHAMAY", "Concert", "Altherax", "Dès 12€", 1))

    def test_noms_proches_meme_salle(self):
        a = [{"n": "Shen Yun 2027", "l": "Palais Nikaïa", "d": ["2027-02-02"], "h": [], "src": "1"}]
        b = [{"n": "SHEN YUN", "l": "Nikaïa", "d": ["2027-02-02"], "h": [], "src": "2"},
             {"n": "SHEN YUN", "l": "Opéra", "d": ["2027-02-02"], "h": [], "src": "3"}]
        ev = c.assembler([a, b], "2026-12-23", "2027-04-01")
        self.assertEqual(sorted(e["src"] for e in ev), ["1", "3"])

    def test_source_en_panne(self):
        avant, c.lire = c.lire, lambda url: '{"ev":[{"n":"A","src":"Panda Events"},{"n":"B","src":"Le 109"}]}'
        try:
            self.assertEqual([e["n"] for e in c.derniers_connus("Panda Events")], ["A"])
        finally:
            c.lire = avant

    def test_doublons_et_dates_passees(self):
        a = [{"n": "Outcast Torino", "l": "Frigo 16", "d": ["2027-01-22"], "h": ["20:00"], "src": "1"}]
        b = [{"n": "OUTCAST  TORINO", "l": "Frigo", "d": ["2027-01-22", "2020-01-01"], "h": [], "src": "2"}]
        ev = c.assembler([a, b], "2026-12-23", "2027-04-01")
        self.assertEqual([(e["src"], e["d"]) for e in ev], [("1", ["2027-01-22"])])

    def test_seances_du_jour_reunies(self):
        a = [{"n": "Ballet", "l": "Opéra", "d": ["2026-12-26"], "h": [h]} for h in ("15:00", "20:00")]
        self.assertEqual(c.assembler([a], "2026-12-23", "2027-04-01")[0]["h"], ["15:00", "20:00"])

if __name__ == "__main__":
    unittest.main()
