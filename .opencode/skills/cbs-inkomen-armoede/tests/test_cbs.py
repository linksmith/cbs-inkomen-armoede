"""Tests voor cbs.py.  Zonder internet:  python3 test_cbs.py
Ook tegen de echte CBS-cijfers:         CBS_LIVE=1 python3 test_cbs.py
De verwachte waarden komen uit het CBS-nieuwsbericht van november 2026, niet uit het script zelf."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
os.environ["CBS_UIT"] = tempfile.mkdtemp()
import cbs  # noqa: E402

LIVE = os.environ.get("CBS_LIVE") == "1"


def draai(*woorden):
    uit = io.StringIO()
    with contextlib.redirect_stdout(uit):
        code = cbs.main(list(woorden))
    return code, uit.getvalue()


class Getallen(unittest.TestCase):
    def test_lezen(self):
        for tekst, getal in {"7,0": 7, "521 duizend": 521000, "1.234": 1234, "1.234,5": 1234.5, "0,714": .714, "3,1 procent": 3.1, "1,1 miljoen": 1.1e6}.items():
            self.assertAlmostEqual(cbs.lees_getal(tekst), getal)

    def test_onzin_stopt(self):
        with self.assertRaises(cbs.Stop):
            cbs.lees_getal("veel")

    def test_schrijven(self):
        self.assertEqual(cbs.nl(1234.5), "1.234,5")
        self.assertEqual(cbs.leesbaar(38.6, "1 000 euro"), "38.600 euro")
        self.assertEqual(cbs.leesbaar(520.5, "x 1 000"), "520.500")
        self.assertEqual(cbs.leesbaar(7.0, "%"), "7,0 procent")

    def test_ontbrekend_is_nooit_nul(self):
        for ruw in ("       .", "", None):
            w, reden = cbs.waarde_van(ruw)
            self.assertIsNone(w)
            self.assertTrue(reden)
        self.assertEqual(cbs.waarde_van("   0.0")[0], 0.0)

    def test_procentpunt(self):
        self.assertEqual(cbs.verschil(2.7, 3.0, "%"), "+0,3 procentpunt")

    def test_ronde_assen(self):
        self.assertEqual(cbs.assen(0, 14.7), [0, 5, 10, 15])
        self.assertEqual(cbs.assen(0, 0.818)[-1], 1.0)
        self.assertLessEqual(cbs.assen(-3, 4)[0], -3)

    def test_gedeelde_plaats(self):
        r = cbs.rang([5, 4, 4, 1])
        self.assertEqual([r(5), r(4), r(1)], [(1, 1), (2, 2), (4, 1)])


class Meegeleverd(unittest.TestCase):
    def test_gemeenten(self):
        self.assertEqual(len(cbs.gebieden()), 342)
        self.assertEqual(len({g["provincie"] for g in cbs.gebieden()}), 12)

    def test_energie_landelijk(self):
        code, uit = draai("energie", "--periode", "alles")
        self.assertEqual(code, 0)
        for getal in ("9,9", "6,9", "6,8", "4,1", "3,7", "6,0"):
            self.assertIn(getal, uit)
        self.assertIn("HUISHOUDENS", uit)

    def test_verschil_loopt_van_oud_naar_nieuw(self):
        """Het bronbestand begint bij 2024. Zonder sorteren leek een daling een stijging."""
        uit = draai("energie", "--regio", "Heerlen", "--periode", "alles")[1]
        self.assertIn("2019 tot 2024: -6,2 procentpunt", uit)

    def test_energie_dubbele_naam_stopt(self):
        self.assertEqual(draai("energie", "--regio", "Utrecht")[0], 2)
        self.assertEqual(draai("energie", "--regio", "gemeente Utrecht")[0], 0)

    def test_energie_meer_regios(self):
        """--regio twee keer: eerst viel de eerste plaats stil weg."""
        uit = draai("energie", "--regio", "Heerlen", "--regio", "nederland")[1]
        self.assertIn("Heerlen", uit)
        self.assertIn("12,6", uit)
        self.assertIn("6,0", uit)
        self.assertIn("Schatting van TNO voor 2025: Heerlen 12,1", uit)

    def test_huur_zijn_twee_soorten(self):
        uit = draai("energie", "--eigendom", "huur")[1]
        self.assertIn("14,1", uit)
        self.assertIn("10,3", uit)

    def test_auto(self):
        self.assertIn("19,0", draai("auto", "--regio", "Terneuzen")[1])
        self.assertIn("(Terneuzen)", draai("auto", "--regio", "buurten in Terneuzen")[1])

    def test_bestandsnamen_botsen_niet(self):
        self.assertNotEqual(cbs.bestandsnaam(None, "86380NED", ["m"], ["gemeenten"], "laatste", []),
                            cbs.bestandsnaam(None, "86380NED", ["m"], ["gemeenten"], "laatste", ["Paar, met kind"]))
        self.assertEqual(cbs.bestandsnaam("q12-A047664-1"), "q12-A047664-1")
        self.assertEqual(cbs.bestandsnaam("mijn cijfers.csv"), "mijn-cijfers")

    def test_energie_onbekende_plaats_stopt(self):
        self.assertEqual(draai("energie", "--regio", "Lutjebroek")[0], 2)

    def test_kaart_en_grafiek(self):
        draai("energie", "--regio", "gemeenten", "--uit", "e")
        pad = str(cbs.onderzoeksmap() / "e.csv")
        code, uit = draai("kaart", pad, "--titel", "Energiearmoede <2024>")
        self.assertEqual(code, 0, uit)
        self.assertIn("342 van 342", uit)
        self.assertIn("&lt;2024&gt;", (cbs.onderzoeksmap() / "e-kaart.html").read_text(encoding="utf-8"))
        self.assertEqual(draai("grafiek", pad)[0], 0)


@unittest.skipUnless(LIVE, "zet CBS_LIVE=1 voor de tests tegen CBS")
class Live(unittest.TestCase):
    def klopt(self, *w):
        code, uit = draai("check", *w)
        self.assertEqual(code, 0, uit)

    def stopt(self, bevat, *w):
        code, uit = draai(*w)
        self.assertEqual(code, 2, uit)
        self.assertIn(bevat, uit)

    def test_nieuwsbericht(self):
        a = ("86453NED", "--meet", "22", "--periode", "2025")
        for regio, w in {"nederland": "3,0", "Vaals": "7,0", "Amsterdam": "6,2", "Den Haag": "6,1", "Rotterdam": "5,8", "gemeente Groningen": "5,7", "Tubbergen": "0,9", "Hattem": "1,0"}.items():
            self.klopt(*a, "--regio", regio, "--waarde", w)
        self.klopt("86453NED", "--meet", "2", "--periode", "2025", "--waarde", "521 duizend")
        self.klopt("86129NED", "--meet", "4", "--periode", "2025", "--kies", "zzp", "--waarde", "4,3")
        self.klopt("86130NED", "--meet", "2", "--periode", "2025", "--waarde", "20")
        self.klopt("86454NED", "--meet", "4", "--periode", "2025", "--waarde", "2,6")

    def test_fout_cijfer_valt_door_de_mand(self):
        self.assertEqual(draai("check", "86453NED", "--meet", "22", "--periode", "2024", "--waarde", "3,1")[0], 1)

    def test_stopgezet(self):
        self.stopt("86453NED", "haal", "86131NED", "--meet", "22")
        self.stopt("OUDE maat", "haal", "86202NED", "--meet", "1")

    def test_lege_kolom_noemt_goede_editie(self):
        self.stopt("85984NED", "haal", "86358NED", "--meet", "PersonenInArmoede_82", "--regio", "buurten in Zwolle")

    def test_dubbelzinnig(self):
        self.stopt("GM0893", "haal", "86453NED", "--meet", "22", "--regio", "Bergen")
        self.stopt("studenten", "haal", "86380NED", "--meet", "4", "--regio", "provincies")
        self.stopt("Amsterdam", "haal", "86453NED", "--meet", "22", "--regio", "Weesp")

    def test_verschil_loopt_van_oud_naar_nieuw_statline(self):
        self.assertIn("2018 tot 2025: -4,1 procentpunt", draai("haal", "86453NED", "--meet", "22", "--periode", "alles")[1])

    def test_buurten(self):
        uit = draai("haal", "85984NED", "--meet", "81", "--regio", "buurten in Zwolle")[1]
        self.assertIn("(Zwolle)", uit)
        self.assertIn("CONTROLEER nummer 1", uit)
        self.assertIn("minder dan 500 inwoners", uit)
        self.stopt("Schildersbuurt", "haal", "85984NED", "--meet", "81", "--regio", "Schilderswijk in Den Haag")

    def test_stijging_heet_geen_daling(self):
        """Tussen 2023 en 2025 daalde de armoede in geen enkele provincie."""
        uit = draai("haal", "86453NED", "--meet", "22", "--regio", "provincies", "--regio", "nederland", "--periode", "2023-2025")[1]
        self.assertIn("Gedaald: 0, gelijk: 0, gestegen: 12", uit)
        self.assertNotIn("Sterkste daling:", uit)
        self.assertEqual(uit.count("Zeeland (PV)"), 1)
        uit = draai("haal", "86453NED", "--meet", "22", "--regio", "gemeenten", "--periode", "2018,2025")[1]
        self.assertIn("Gedaald: 341, gelijk: 0, gestegen: 1", uit)
        self.assertRegex(uit, r"Rozendaal +1,2 +2,3 +\+1,1 procentpunt")

    def test_bijna_arm(self):
        self.klopt("86453NED", "--meet", "bijna-arm", "--regio", "nederland", "--periode", "2025", "--waarde", "6,2")
        self.klopt("86453NED", "--meet", "bijna-arm", "--regio", "Heerlen", "--periode", "2025", "--waarde", "12,1")
        self.assertIn("telt de armen NIET mee", draai("haal", "85984NED", "--meet", "82", "--regio", "gemeente Den Haag")[1])
        self.assertIn("telt de armen MEE", draai("haal", "86453NED", "--meet", "36", "--regio", "Heerlen")[1])

    def test_plaats_van_gemeente(self):
        self.assertIn("Plaats van Vaals: 1 van 342", draai("haal", "86453NED", "--meet", "22", "--regio", "Vaals")[1])

    def test_nederland_telt_niet_mee_in_ranglijst(self):
        uit = draai("haal", "86453NED", "--meet", "2", "--regio", "provincies", "--regio", "nederland")[1]
        self.assertRegex(uit, r"\n1 +Zuid-Holland")
        self.assertNotIn("opvang", uit)

    def test_check_verschil(self):
        code, uit = draai("check", "86129NED", "--meet", "4", "--periode", "2024,2025", "--waarde", "0,2")
        self.assertEqual(code, 0, uit)
        self.assertIn("PROCENTPUNT", uit)
        self.assertIn("tussen 5 en 16 procent", uit)       # echt: 7,5; uit de afgeronde cijfers leek het 10,5

    def test_zonder_kolom_noemt_kolommen(self):
        self.stopt("PersonenArmRelatief_22", "haal", "86453NED")
        self.stopt("OUDE maat", "haal", "86202NED")

    def test_profiel(self):
        code, uit = draai("profiel", "Kantorenterrein Oosterenk in Zwolle")
        self.assertEqual(code, 0, uit)
        self.assertIn("27,3", uit)

    def test_te_weinig_cijfers_geen_ranglijst(self):
        self.assertIn("GEEN RANGLIJST", draai("haal", "85984NED", "--meet", "83", "--regio", "buurten")[1])

    # --- gevonden door een onafhankelijke controleur (26-12-2026)

    def test_check_keurt_geen_fout_cijfer_goed(self):
        a = ("check", "86453NED", "--periode", "2025")
        self.assertEqual(draai(*a, "--meet", "22", "--regio", "nederland", "--waarde", "2.6")[0], 1)
        self.assertEqual(draai(*a, "--meet", "22", "--regio", "Vaals", "--waarde", "7.4")[0], 1)
        self.assertEqual(draai(*a, "--meet", "2", "--regio", "Vaals", "--waarde", "1000")[0], 1)
        self.klopt("84476NED", "--meet", "1", "--kies", "Vermogen", "--periode", "2025", "--waarde", "0.714")
        self.klopt("85968NED", "--meet", "Overheidssaldo_3", "--periode", "2025", "--waarde=-18,9 miljard")

    def test_gemeente_is_geen_dorp_elders(self):
        t = cbs.Tabel("85984NED")
        for g in cbs.gebieden():
            naam = cbs.re.sub(r"\s*\(.*\)", "", g["naam"])
            try:
                self.assertEqual(t.een_regio("gemeente " + naam)["code"], g["code"], naam)
            except cbs.Stop as e:
                self.assertIn(g["code"], str(e), naam)
        self.assertEqual(t.een_regio("Hengelo")["code"], "GM0164")

    def test_zelfde_titel_andere_eenheid(self):
        uit = draai("haal", "85968NED", "--meet", "Overheidssaldo_3", "--meet", "Overheidssaldo_14", "--periode", "2025")[1]
        self.assertIn("-18.895", uit)
        self.assertIn("-1,6", uit)

    def test_ongelijkheid_vraagt_om_keuze(self):
        self.stopt("Gestandaardiseerd inkomen", "haal", "84476NED", "--meet", "1")

    def test_periode_zonder_jaren_en_lijsten(self):
        self.stopt("alleen over 2024", "check", "85984NED", "--meet", "81", "--regio", "GM0344", "--periode", "2019", "--waarde", "4,0")
        self.stopt("2015", "haal", "86453NED", "--meet", "22", "--periode", "2015,2018,2025")

    def test_richting(self):
        self.assertEqual(draai("check", "86453NED", "--meet", "22", "--periode", "2018,2025", "--waarde", "+4,1")[0], 1)
        self.assertEqual(draai("check", "86453NED", "--meet", "22", "--periode", "2018,2025", "--waarde", "4,1")[0], 0)
        self.assertNotIn("procent)", draai("haal", "83694NED", "--meet", "1", "--periode", "2022-2025")[1])

    def test_koppel_uitzonderingen_bij_dalend_verband(self):
        draai("haal", "86453NED", "--meet", "22", "--regio", "gemeenten", "--regio", "nederland", "--uit", "k1")
        draai("haal", "86380NED", "--meet", "4", "--regio", "gemeenten", "--kies", "excl. studenten", "--uit", "k2")
        uit = draai("koppel", "k1", "k2")[1].split("Uitzonderingen")[1]
        self.assertIn("Wassenaar", uit)
        self.assertNotIn("Vaals", uit)

    def test_grafiek_bron_uit_eigen_bestand(self):
        draai("haal", "86453NED", "--meet", "22", "--regio", "gemeenten", "--uit", "armoede")
        draai("haal", "86454NED", "--meet", "4", "--regio", "gemeenten", "--uit", "kinderen-armoede")
        draai("kaart", "armoede")
        self.assertIn("86453NED", (cbs.onderzoeksmap() / "armoede-kaart.html").read_text(encoding="utf-8"))

    def test_verzonnen_tabel(self):
        self.stopt("bestaat niet", "tabel", "99999NED")

    def test_eenheid_van_cbs_verbeterd(self):
        self.assertIn("25.300", draai("haal", "86453NED", "--meet", "1", "--regio", "Aa en Hunze")[1])

    def test_alle_gemeenten_en_koppel(self):
        code, uit = draai("haal", "86453NED", "--meet", "22", "--regio", "gemeenten", "--uit", "arm")
        self.assertEqual(code, 0)
        self.assertIn("Met cijfer: 342", uit)
        draai("haal", "86380NED", "--meet", "4", "--regio", "gemeenten", "--kies", "excl. studenten", "--uit", "ink")
        code, uit = draai("koppel", str(cbs.onderzoeksmap() / "arm.csv"), str(cbs.onderzoeksmap() / "ink.csv"))
        self.assertEqual(code, 0, uit)
        self.assertIn("negatief", uit)
        self.assertIn("geen oorzaak", uit)

    def test_kerntabellen_bestaan_nog(self):
        nu = {r["Identifier"]: r["OutputStatus"] for r in cbs.catalogus()}
        for t, k in cbs.kennis()["tabellen"].items():
            self.assertEqual(nu.get(t), "Gediscontinueerd" if k.get("stop") else "Regulier", t)
            if not k.get("stop"):
                sleutels = {m["key"] for m in cbs.Tabel(t).maten}
                self.assertFalse(set(k.get("vaak", [])) - sleutels, t)


if __name__ == "__main__":
    unittest.main()
