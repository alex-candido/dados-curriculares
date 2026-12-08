import csv
import sys

import pdfplumber
import pypdfium2
from django.conf import settings
from django.core.management.base import BaseCommand

from collect.models import SigaaCurriculum
from collect.sigaa import sigaa

sys.path.insert(0, str(settings.REPO_DIR / "extractor"))

import ppc  # noqa: E402

FIELDS = ["sigaa_id", "course", "curriculum", "components", "recognized", "mandatory", "mandatory_recognized",
          "pairs", "problems", "status"]


def table_lines(path):
    doc = pypdfium2.PdfDocument(path)
    pages = [i for i in range(len(doc)) if "requisit" in doc[i].get_textpage().get_text_range().lower()]
    doc.close()
    lines = []
    with pdfplumber.open(path) as pdf:
        for i in pages:
            lines += (pdf.pages[i].extract_text() or "").splitlines()
    return lines


class Command(BaseCommand):
    help = "Extrai os pré-requisitos dos PPCs baixados e grava um resumo por curso em .cache/<instituição>/prereqs/."

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("--only", default="", help="ids do SIGAA separados por vírgula, para testar uma amostra")

    def handle(self, institution, only, **options):
        base = settings.CACHE_DIR / institution
        out = base / "prereqs"
        out.mkdir(exist_ok=True)
        summary = []
        downloaded = [r for r in csv.DictReader(open(base / "ppc" / "index.csv", encoding="utf-8")) if r["status"] == "baixado"
                      and (not only or r["sigaa_id"] in only.split(","))]
        for n, row in enumerate(downloaded, 1):
            curricula = SigaaCurriculum.objects.filter(course__institution=institution, course__sigaa_id=row["sigaa_id"],
                                                       collections__ok=True).distinct()
            cur = max(curricula, key=lambda c: c.code, default=None)
            entry = dict(sigaa_id=row["sigaa_id"], course=row["course"], curriculum=cur.code if cur else "")
            if not cur:
                summary.append(dict(entry, status="sem relatório"))
                continue
            comps = sigaa.parse(settings.REPO_DIR / cur.collections.filter(ok=True).first().file)
            try:
                result = ppc.extract(table_lines(str(settings.REPO_DIR / row["file"])), comps)
            except Exception as error:
                self.stderr.write(f"{row['course']}: {error}")
                summary.append(dict(entry, status="erro"))
                continue
            mandatory = [c for c, v in comps.items() if v["nature"] == "MANDATORY"]
            got = sum(1 for c in mandatory if c in result)
            pairs = sorted((a, b) for a, bs in result.items() for b in bs)
            target = out / f"{row['sigaa_id']}-{cur.code.replace('/', '-')}.csv"
            previous = sum(1 for _ in open(target, encoding="utf-8")) - 1 if target.exists() else 0
            if pairs and len(pairs) > previous:
                with open(target, "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["component_code", "prerequisite_code"])
                    w.writerows(pairs)
            share = got / len(mandatory) if mandatory else 0
            status = "bom" if share >= 0.8 else "parcial" if share >= 0.3 else "nada reconhecido"
            summary.append(dict(entry, components=len(comps), recognized=len(result), mandatory=len(mandatory),
                                mandatory_recognized=got, pairs=len(pairs), problems=len(ppc.check(result, comps)),
                                status=status))
            self.stdout.write(f"[{n}/{len(downloaded)}] {row['course']}: {status} ({got}/{len(mandatory)})")
        if only:
            return
        with open(out / "index.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(summary)
        counts = {}
        for s in summary:
            counts[s["status"]] = counts.get(s["status"], 0) + 1
        self.stdout.write(f"fim: {counts}")
