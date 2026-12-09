import csv
import json
import sys

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from collect import export
from collect.models import SigaaCourse, SigaaCurriculum
from collect.sigaa import sigaa

sys.path.insert(0, str(settings.REPO_DIR / "extractor"))

import ppc  # noqa: E402


def priority_courses(institution):
    for p in csv.DictReader(open(settings.REPO_DIR / "extractor" / "priorities.csv", encoding="utf-8")):
        if p["institution"] != institution:
            continue
        for c in SigaaCourse.objects.filter(institution=institution):
            if (c.name == p["course"] or c.name.startswith(p["course"] + " (")) and p["city"] in c.detail.upper():
                yield c, p["campus"]


def clean(pairs, comps):
    kept = {(a, b) for a, b in pairs
            if not (comps[a].get("term") and comps[b].get("term") and comps[b]["term"] >= comps[a]["term"])}
    return kept, len(pairs) - len(kept)


class Command(BaseCommand):
    help = "Exporta para data/ os cursos de extractor/priorities.csv que têm pré-requisitos (Gemini ou extrator)."

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, institution, dry_run, **options):
        base = settings.CACHE_DIR / institution
        script = {r["sigaa_id"]: r for r in csv.DictReader(open(base / "prereqs" / "index.csv", encoding="utf-8"))} \
            if (base / "prereqs" / "index.csv").exists() else {}
        sigaa.use(institution)
        need_gemini, exported, pending = [], 0, []
        for course, campus in priority_courses(institution):
            cur = max(SigaaCurriculum.objects.filter(course=course, collections__ok=True).distinct(),
                      key=lambda c: c.code, default=None)
            if not cur:
                pending.append(f"{course.name}: sem relatório")
                continue
            report = settings.REPO_DIR / cur.collections.filter(ok=True).first().file
            comps = sigaa.parse(report)
            tag = f"{course.sigaa_id}-{cur.code.replace('/', '-')}"
            gemini, rules = base / "prereqs-gemini" / f"{tag}.json", base / "prereqs" / f"{tag}.csv"
            if gemini.exists():
                data = json.loads(gemini.read_text(encoding="utf-8"))
                pairs = {(i["component_code"], b) for i in data["items"] if i["component_code"] in comps
                         for b in i["prerequisite_codes"] if b in comps and b != i["component_code"]}
                method = f"pelo Gemini ({data['model']})"
            elif script.get(course.sigaa_id, {}).get("status") == "bom" and rules.exists():
                pairs = {(r["component_code"], r["prerequisite_code"]) for r in csv.DictReader(open(rules, encoding="utf-8"))}
                method = "pelo extrator por regras"
            else:
                need_gemini.append(course.sigaa_id)
                pending.append(f"{course.name} ({course.detail}): precisa do Gemini")
                continue
            pairs, dropped = clean(pairs, comps)
            header = export.read_header(report.read_text(encoding="utf-8"))
            city = course.detail.strip()
            header["name"] = course.name if city.upper() == "FORTALEZA" else f"{course.name} ({city.title()})"
            url = f"{sigaa.BASE}ppp.jsf?lc=pt_BR&id={course.sigaa_id}"
            notes = f"Extraídos do PPC {method}; {dropped} pares descartados por virem de semestre igual ou posterior"
            source = dict(scope="prerequisites", description="Projeto Pedagógico do Curso (SIGAA)", url=url,
                          collected_at=f"{cur.collections.filter(ok=True).first().created_at:%Y-%m-%d}", notes=notes)
            r = export.build(settings.REPO_DIR, institution, header, comps,
                             f"{sigaa.BASE}curriculo.jsf?lc=pt_BR&id={course.sigaa_id}", source["collected_at"],
                             current=True, campus=campus, prerequisites=pairs, prereq_source=source)
            line = f"{course.name} {cur.code}: {len(pairs)} pré-requisitos {method}, {dropped} descartados"
            if any("já está em data/" in e for e in r["errors"]):
                if not dry_run and export.add_prerequisites(settings.REPO_DIR, institution, r["slug"], cur.code, pairs, source):
                    exported += 1
                    line += " → pré-requisitos acrescentados à estrutura existente"
                else:
                    line += " → já está em data/ com pré-requisitos"
            elif r["errors"]:
                pending.append(f"{course.name}: {'; '.join(r['errors'])}")
                continue
            elif not dry_run:
                export.write(settings.REPO_DIR, institution, r)
                exported += 1
                line += f" → exportado ({r['slug']})"
            self.stdout.write(line)
        self.stdout.write(f"pendentes ({len(pending)}):\n  " + "\n  ".join(pending))
        self.stdout.write(f"para o Gemini: {','.join(need_gemini)}")
        if exported:
            call_command("load_data")
        self.stdout.write(f"exportados: {exported}")
