import csv
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from collect import export

HEADER = """Código:
2023.1
Matriz Curricular:
ENGENHARIA CIVIL - FORTALEZA - Presencial - MT - BACHARELADO
Carga Horária:
TotalMínima
3600,
Optativas Mínima
240
Prazos em Períodos Letivo:
Mínimo
10,
Médio
10,
Máximo
15
"""

ITEMS = {
    "CD0381": dict(name="FUNDAMENTOS DE FÍSICA I", hours=64, nature="MANDATORY", term=1),
    "TL0017": dict(name="CÁLCULO I", hours=64, nature="MANDATORY", term=1),
    "ENGC0003": dict(name="ESTÁGIO CURRICULAR SUPERVISIONADO", hours=160, nature="MANDATORY", term=10),
    "TC0999": dict(name="TÓPICOS ESPECIAIS EM ESTRUTURAS", hours=64, nature="ELECTIVE", term=None),
}


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class ExportTest(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        base = self.repo / "data" / "ufc"
        write_csv(base / "campuses.csv", ["slug", "name", "city", "state", "country"],
                  [["pici", "Campus do Pici", "Fortaleza", "CE", "BR"]])
        write_csv(base / "components.csv", ["code", "name", "workload_hours", "kind", "activity_type"],
                  [["CD0381", "Fundamentos de Física I", "64", "DISCIPLINE", ""]])
        write_csv(base / "courses.csv", ["campus", "slug", "name", "degree", "modality", "shift"],
                  [["pici", "engenharia-de-computacao", "Engenharia de Computação", "BACHELOR", "IN_PERSON", "FULL_TIME"]])

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, header=HEADER, items=ITEMS, **extra):
        return export.build(self.repo, "ufc", export.read_header(header), items,
                            "https://si3.ufc.br/x?id=657474", "2026-12-08", current=True, **extra)

    PREREQ_SOURCE = dict(scope="prerequisites", description="PPC do curso (SIGAA)", url="https://si3.ufc.br/ppc",
                         collected_at="2026-12-08", notes="Extraídos pelo Gemini")

    def test_given_campus_is_used_without_warning(self):
        r = self.build(header=HEADER.replace("FORTALEZA", "RUSSAS"), campus="pici")
        self.assertEqual((r["errors"], r["campus"]), ([], "pici"))
        self.assertFalse(any("campus" in w for w in r["warnings"]))

    def test_write_with_prerequisites(self):
        r = self.build(prerequisites=[("TL0017", "CD0381")], prereq_source=self.PREREQ_SOURCE)
        self.assertFalse(any("pré-requisitos" in w for w in r["warnings"]))
        export.write(self.repo, "ufc", r)
        kdir = self.repo / "data" / "ufc" / "courses" / "engenharia-civil" / "2023.1"
        self.assertEqual(read_csv(kdir / "prerequisites.csv"), [{"component_code": "TL0017", "prerequisite_code": "CD0381"}])
        self.assertEqual(read_csv(kdir / "sources.csv")[1]["notes"], "Extraídos pelo Gemini")

    def test_add_prerequisites_to_existing_structure_without_them(self):
        export.write(self.repo, "ufc", self.build())
        self.assertTrue(export.add_prerequisites(self.repo, "ufc", "engenharia-civil", "2023.1",
                                                 [("TL0017", "CD0381")], self.PREREQ_SOURCE))
        kdir = self.repo / "data" / "ufc" / "courses" / "engenharia-civil" / "2023.1"
        self.assertEqual(len(read_csv(kdir / "prerequisites.csv")), 1)
        self.assertEqual([s["notes"] for s in read_csv(kdir / "sources.csv")][1], "Extraídos pelo Gemini")
        self.assertFalse(export.add_prerequisites(self.repo, "ufc", "engenharia-civil", "2023.1",
                                                  [("TL0017", "CD0381")], self.PREREQ_SOURCE))

    def test_read_header(self):
        h = export.read_header(HEADER)
        self.assertEqual(h["code"], "2023.1")
        self.assertEqual((h["name"], h["city"]), ("ENGENHARIA CIVIL", "FORTALEZA"))
        self.assertEqual((h["degree"], h["modality"], h["shift"]), ("BACHELOR", "IN_PERSON", "FULL_TIME"))
        self.assertEqual((h["total_min_hours"], h["elective_min_hours"]), (3600, 240))
        self.assertEqual((h["min_semesters"], h["standard_semesters"], h["max_semesters"]), (10, 10, 15))

    def test_read_header_with_qualification_in_matrix_line(self):
        h = export.read_header(HEADER.replace("ENGENHARIA CIVIL - FORTALEZA - Presencial - MT - BACHARELADO",
            "CIÊNCIAS ECONÔMICAS (DIURNO) - FORTALEZA - Presencial - BACHARELADO EM CIENCIAS ECONOMICAS - MT - BACHARELADO"))
        self.assertEqual((h["name"], h["city"], h["shift"], h["degree"]),
                         ("CIÊNCIAS ECONÔMICAS (DIURNO)", "FORTALEZA", "FULL_TIME", "BACHELOR"))

    def test_read_header_with_dash_in_course_name(self):
        h = export.read_header(HEADER.replace("ENGENHARIA CIVIL - FORTALEZA - Presencial - MT - BACHARELADO",
            "COMUNICAÇÃO SOCIAL - JORNALISMO - FORTALEZA - Presencial - TN - BACHARELADO"))
        self.assertEqual((h["name"], h["city"], h["modality"], h["shift"]),
                         ("COMUNICAÇÃO SOCIAL - JORNALISMO", "FORTALEZA", "IN_PERSON", "EVENING"))

    def test_read_header_maps_three_shift_course_to_full_time(self):
        h = export.read_header(HEADER.replace(" - MT - ", " - MTN - "))
        self.assertEqual(h["shift"], "FULL_TIME")

    def test_read_header_maps_formacao_to_bachelor(self):
        h = export.read_header(HEADER.replace(" - MT - BACHARELADO", " - MT - FORMAÇÃO"))
        self.assertEqual(h["degree"], "BACHELOR")

    def test_read_header_maps_any_licenciatura_to_licentiate(self):
        h = export.read_header(HEADER.replace(" - MT - BACHARELADO", " - MT - LICENCIATURA PLENA"))
        self.assertEqual(h["degree"], "LICENTIATE")

    def test_title_capitalizes_word_inside_parentheses(self):
        self.assertEqual(export.title("CIÊNCIA DA COMPUTAÇÃO (CRATEÚS)"), "Ciência da Computação (Crateús)")

    def test_title_keeps_small_words_and_roman_numerals(self):
        self.assertEqual(export.title("FUNDAMENTOS E EXPRESSÃO GRÁFICA DE PROJETOS"),
                         "Fundamentos e Expressão Gráfica de Projetos")
        self.assertEqual(export.title("MECÂNICA PARA ENGENHARIA CIVIL II"), "Mecânica para Engenharia Civil II")
        self.assertEqual(export.title("MATEMÁTICA APLICADA À ENGENHARIA"), "Matemática Aplicada à Engenharia")
        self.assertEqual(export.title("INTRODUÇÃO ÀS CIÊNCIAS SOCIAIS"), "Introdução às Ciências Sociais")

    def test_classify_activities(self):
        self.assertEqual(export.classify("ESTÁGIO CURRICULAR SUPERVISIONADO"), ("ACTIVITY", "INTERNSHIP"))
        self.assertEqual(export.classify("ATIVIDADES COMPLEMENTARES"), ("ACTIVITY", "COMPLEMENTARY"))
        self.assertEqual(export.classify("UNIDADE CURRICULAR ESPECIAL DE EXTENSÃO"), ("ACTIVITY", "EXTENSION"))
        self.assertEqual(export.classify("TRABALHO DE CONCLUSÃO DE CURSO I"), ("ACTIVITY", "FINAL_PROJECT"))
        self.assertEqual(export.classify("CÁLCULO I"), ("DISCIPLINE", ""))

    def test_build_new_course(self):
        r = self.build()
        self.assertEqual(r["errors"], [])
        self.assertEqual((r["slug"], r["campus"]), ("engenharia-civil", "pici"))
        self.assertEqual([c["code"] for c in r["new_components"]], ["TL0017", "ENGC0003", "TC0999"])
        self.assertEqual(r["new_components"][1]["kind"], "ACTIVITY")
        cur = r["curriculum"]
        self.assertEqual((cur["mandatory_hours"], cur["activity_hours"], cur["elective_min_hours"]), (128, 160, 240))
        self.assertEqual(cur["min_hours_per_term"], "")
        self.assertTrue(any("horas" in w for w in r["warnings"]))
        self.assertTrue(any("pré-requisitos" in w for w in r["warnings"]))
        self.assertTrue(any("campus" in w for w in r["warnings"]))

    def test_build_flags_name_and_hours_differences_of_existing_components(self):
        items = dict(ITEMS, CD0381=dict(ITEMS["CD0381"], hours=96))
        self.assertTrue(any("CD0381" in w for w in self.build(items=items)["warnings"]))

    def test_build_refuses_curriculum_already_in_data(self):
        cdir = self.repo / "data" / "ufc" / "courses" / "engenharia-civil"
        write_csv(cdir / "curricula.csv", ["code"], [["2023.1"]])
        self.assertTrue(self.build()["errors"])

    def test_build_refuses_city_without_campus(self):
        self.assertTrue(self.build(header=HEADER.replace("FORTALEZA", "RUSSAS"))["errors"])

    def test_write_creates_course_files(self):
        r = self.build()
        export.write(self.repo, "ufc", r)
        base = self.repo / "data" / "ufc"
        self.assertEqual(len(read_csv(base / "components.csv")), 4)
        self.assertEqual(read_csv(base / "components.csv")[1]["name"], "Cálculo I")
        self.assertEqual(read_csv(base / "courses.csv")[-1]["slug"], "engenharia-civil")
        cdir = base / "courses" / "engenharia-civil"
        self.assertEqual(read_csv(cdir / "curricula.csv")[0]["total_min_hours"], "3600")
        self.assertEqual(len(read_csv(cdir / "2023.1" / "components.csv")), 4)
        self.assertEqual(read_csv(cdir / "2023.1" / "components.csv")[3]["suggested_term"], "")
        self.assertEqual(read_csv(cdir / "2023.1" / "prerequisites.csv"), [])
        self.assertEqual([s["scope"] for s in read_csv(cdir / "2023.1" / "sources.csv")], ["components", "prerequisites"])
