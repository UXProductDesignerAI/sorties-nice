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

class Collecte(unittest.TestCase):
    def test_ville(self):
        e = next(c.page_ville(VILLE))
        self.assertEqual((e["n"], e["ty"], e["h"], e["free"], e["l"]),
                         ("Concert d’essai", "Concert", ["19:00"], 1, "Salle A"))

    def test_mama(self):
        e = next(c.page_mama(MAMA))
        self.assertEqual((e["d"], e["ty"], e["h"]),
                         (["2026-12-26", "2027-01-09"], "Soirée", ["20:30-00:30"]))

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
