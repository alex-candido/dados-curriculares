import time

from django.conf import settings
from django.core.management.base import BaseCommand

from collect.models import Collection, SigaaCourse, SigaaCurriculum
from collect.sigaa import sigaa


class Command(BaseCommand):
    help = "Descobre os cursos de uma instituição no SIGAA, lista as estruturas e baixa os relatórios que faltam."

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("--pause", type=float, default=1.0, help="segundos entre pedidos ao SIGAA")

    def handle(self, institution, pause, **options):
        sigaa.use(institution)
        for c in sigaa.list_courses():
            SigaaCourse.objects.update_or_create(institution=institution, sigaa_id=c["id"],
                                                 defaults={"name": c["name"], "detail": c["detail"]})
        courses = SigaaCourse.objects.filter(institution=institution)
        ok = failed = skipped = 0
        for n, course in enumerate(courses, 1):
            time.sleep(pause)
            try:
                codes = sigaa.list_curricula(course.sigaa_id)
            except Exception as error:
                self.stderr.write(f"{course}: estruturas falharam ({error})")
                failed += 1
                continue
            for code in codes:
                cur, _ = SigaaCurriculum.objects.get_or_create(course=course, code=code)
                if cur.collections.filter(ok=True).exists():
                    skipped += 1
                    continue
                out = settings.CACHE_DIR / institution / f"{course.sigaa_id}-{code.replace('/', '-')}.md"
                out.parent.mkdir(parents=True, exist_ok=True)
                run = Collection(curriculum=cur, file=str(out.relative_to(settings.REPO_DIR)))
                time.sleep(pause)
                try:
                    run.components = sigaa.report(course.sigaa_id, code, str(out))
                    run.ok = True
                    ok += 1
                except (Exception, SystemExit) as error:
                    run.log = repr(error)
                    failed += 1
                run.save()
            self.stdout.write(f"[{n}/{courses.count()}] {course}: {', '.join(codes) or 'sem estruturas'}")
        self.stdout.write(f"fim: {ok} relatórios baixados, {skipped} já existiam, {failed} falhas")
