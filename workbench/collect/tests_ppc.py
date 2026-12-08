import sys

from django.conf import settings
from django.test import SimpleTestCase

sys.path.insert(0, str(settings.REPO_DIR / "extractor"))

import ppc  # noqa: E402

COMPONENTS = {
    "CD0381": dict(name="FUNDAMENTOS DE FÍSICA I", term=1),
    "CD0382": dict(name="FUNDAMENTOS DE FÍSICA II", term=2),
    "CB0702": dict(name="ÁLGEBRA LINEAR", term=2),
    "TD0919": dict(name="MATEMÁTICA APLICADA A ENGENHARIA CIVIL", term=3),
    "TB0787": dict(name="MECÂNICA PARA ENGENHARIA CIVIL I", term=3),
    "TB0789": dict(name="MECÂNICA PARA ENGENHARIA CIVIL II", term=4),
    "AC0490": dict(name="INTRODUÇÃO À AGRONOMIA", term=1),
    "AC0491": dict(name="AGRONOMIA APLICADA", term=2),
    "FNA0010": dict(name="ESTATÍSTICA ECONÔMICA I", term=2),
    "FNA0012": dict(name="ESTATÍSTICA ECONÔMICA II", term=3),
}


class PpcTest(SimpleTestCase):
    def test_prerequisite_by_name_when_own_code_is_missing(self):
        r = ppc.extract(["2 Fundamentos de Física II - Obrig 64 64 0 0 0 Fundamentos de Física I CD0327"], COMPONENTS)
        self.assertEqual(r["CD0382"], {"CD0381"})

    def test_row_without_prerequisite(self):
        r = ppc.extract(["2 Álgebra Linear CB0702 Obrig 64 64 0 0 0 -"], COMPONENTS)
        self.assertEqual(r["CB0702"], set())

    def test_prerequisite_on_the_next_line(self):
        r = ppc.extract(["3 Matemática Aplicada a Engenharia Civil TD0919 Obrig 48 48 0 0 0", "CB0702 Álgebra Linear",
                         "Texto qualquer do PPC"], COMPONENTS)
        self.assertEqual(r["TD0919"], {"CB0702"})

    def test_code_and_name_of_same_prerequisite_count_once(self):
        r = ppc.extract(["4 Mecânica para Engenharia Civil II TB0789 Obrig 48 48 0 0 0 TB0787 Mecânica para Engenharia Civil I"],
                        COMPONENTS)
        self.assertEqual(r["TB0789"], {"TB0787"})

    def test_row_without_nature_word(self):
        r = ppc.extract(["AC Agronomia aplicada 4 64 30 34 0 Introdução à agronomia AC0480"], COMPONENTS)
        self.assertEqual(r["AC0491"], {"AC0490"})

    def test_old_codes_are_translated_through_the_equivalence_column(self):
        r = ppc.extract(["EF0418 Estatística Econômica I 64 64 FNA0010",
                         "EF0419 Estatística Econômica II 64 64 EF0418 FNA0012"], COMPONENTS)
        self.assertEqual(r["FNA0012"], {"FNA0010"})
        self.assertEqual(r["FNA0010"], set())

    def test_check_flags_cycles_and_late_prerequisites(self):
        problems = ppc.check({"CD0382": {"CD0381"}, "CD0381": {"CD0382"}}, COMPONENTS)
        self.assertTrue(any("ciclo" in p for p in problems))
        self.assertTrue(any("CD0381" in p and "semestre" in p for p in problems))
