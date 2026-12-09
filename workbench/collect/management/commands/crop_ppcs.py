import csv
import sys

import pypdfium2
from django.conf import settings
from django.core.management.base import BaseCommand

from collect.models import SigaaCurriculum
from collect.sigaa import sigaa

sys.path.insert(0, str(settings.REPO_DIR / "extractor"))

import ppc  # noqa: E402


def score(text, components, names):
    codes = set(ppc.CODE.findall(text)) & set(components)
    return len(codes) + len(ppc.names_in(text, names))


class Command(BaseCommand):
    help = "Recorta de cada PPC as páginas da tabela de pré-requisitos para .cache/<instituição>/ppc-recortes/."

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("--only", default="", help="ids do SIGAA separados por vírgula")
        parser.add_argument("--min-score", type=int, default=5, help="cadeiras do curso citadas na página")

    def handle(self, institution, only, min_score, **options):
        base = settings.CACHE_DIR / institution
        out = base / "ppc-recortes"
        out.mkdir(exist_ok=True)
        summary = []
        for row in csv.DictReader(open(base / "ppc" / "index.csv", encoding="utf-8")):
            if row["status"] != "baixado" or (only and row["sigaa_id"] not in only.split(",")):
                continue
            curricula = SigaaCurriculum.objects.filter(course__institution=institution, course__sigaa_id=row["sigaa_id"],
                                                       collections__ok=True).distinct()
            cur = max(curricula, key=lambda c: c.code, default=None)
            if not cur:
                continue
            comps = sigaa.parse(settings.REPO_DIR / cur.collections.filter(ok=True).first().file)
            names = {ppc.norm(c["name"]): code for code, c in comps.items()}
            doc = pypdfium2.PdfDocument(str(settings.REPO_DIR / row["file"]))
            texts = [doc[i].get_textpage().get_text_range() for i in range(len(doc))]
            scores = [score(t, comps, names) for t in texts]
            pages = set()
            for i, t in enumerate(texts):
                if "requisit" in t.lower() and scores[i] >= min_score:
                    j = i
                    while j < len(texts) and scores[j] >= min_score and (j == i or j not in pages):
                        pages.add(j)
                        j += 1
            if not pages:
                best = sorted((i for i, sc in enumerate(scores) if sc >= 3), key=lambda i: -scores[i])[:12]
                pages = set(best)
            pages = sorted(pages)
            no_text = sum(1 for t in texts if len(t.strip()) < 50)
            status = "recortado" if pages else "sem páginas com cadeiras"
            if pages:
                crop = pypdfium2.PdfDocument.new()
                crop.import_pages(doc, pages)
                crop.save(str(out / f"{row['sigaa_id']}.pdf"))
            doc.close()
            summary.append(dict(sigaa_id=row["sigaa_id"], course=row["course"], curriculum=cur.code, total_pages=len(texts),
                                pages_without_text=no_text, pages=" ".join(str(p + 1) for p in pages), status=status))
            self.stdout.write(f"{row['course']}: {status}, páginas {' '.join(str(p + 1) for p in pages)[:60]} "
                              f"(de {len(texts)}; {no_text} sem texto)")
        if not only:
            with open(out / "index.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(summary[0]))
                w.writeheader()
                w.writerows(summary)
