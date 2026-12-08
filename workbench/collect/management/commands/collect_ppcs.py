import csv
import time

from django.conf import settings
from django.core.management.base import BaseCommand

from collect.models import SigaaCourse
from collect.sigaa import sigaa


class Command(BaseCommand):
    help = "Baixa o PDF do PPC de cada curso já descoberto no SIGAA para .cache/<instituição>/ppc/."

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("--pause", type=float, default=1.0, help="segundos entre pedidos ao SIGAA")

    def handle(self, institution, pause, **options):
        sigaa.use(institution)
        folder = settings.CACHE_DIR / institution / "ppc"
        folder.mkdir(parents=True, exist_ok=True)
        index = folder / "index.csv"
        done = {r["sigaa_id"]: r for r in csv.DictReader(open(index, encoding="utf-8"))} if index.exists() else {}
        courses = SigaaCourse.objects.filter(institution=institution)
        for n, course in enumerate(courses, 1):
            if course.sigaa_id in done and done[course.sigaa_id]["status"] != "erro":
                continue
            out = folder / f"{course.sigaa_id}.pdf"
            time.sleep(pause)
            try:
                status = "baixado" if sigaa.ppc(course.sigaa_id, str(out)) else "sem PPC"
            except Exception as error:
                status = "erro"
                self.stderr.write(f"{course}: {error}")
            done[course.sigaa_id] = dict(sigaa_id=course.sigaa_id, course=str(course), status=status,
                                         file=str(out.relative_to(settings.REPO_DIR)) if status == "baixado" else "")
            with open(index, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["sigaa_id", "course", "status", "file"])
                w.writeheader()
                w.writerows(done.values())
            self.stdout.write(f"[{n}/{courses.count()}] {course}: {status}")
        counts = {}
        for r in done.values():
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        self.stdout.write(f"fim: {counts}")
