import csv

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from catalog import models as m


def rows(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Command(BaseCommand):
    help = "Apaga o banco local e carrega de novo os CSVs de data/ e curation/ (os CSVs são a fonte da verdade)."

    @transaction.atomic
    def handle(self, *args, **options):
        data, curation = settings.REPO_DIR / "data", settings.REPO_DIR / "curation"
        m.Institution.objects.all().delete()
        for r in rows(data / "institutions.csv"):
            inst = m.Institution.objects.create(**r)
            base = data / inst.slug
            campuses = {r["slug"]: m.Campus.objects.create(institution=inst, **r) for r in rows(base / "campuses.csv")}
            comps = {}
            for r in rows(base / "components.csv"):
                comps[r["code"]] = m.Component.objects.create(institution=inst, **r)
            for r in rows(base / "equivalences.csv"):
                m.Equivalence.objects.create(component=comps[r["component_code"]], alternative=r["alternative"], code=r["code"])
            for c in rows(base / "courses.csv"):
                course = m.Course.objects.create(institution=inst, campus=campuses[c.pop("campus")], **c)
                cdir = base / "courses" / course.slug
                for k in rows(cdir / "curricula.csv"):
                    k["current"] = k["current"].lower() == "true"
                    k = {key: value if value != "" else None for key, value in k.items()}
                    cur = m.Curriculum.objects.create(course=course, **k)
                    kdir = cdir / cur.code
                    items = {}
                    for r in rows(kdir / "components.csv"):
                        items[r["component_code"]] = m.CurriculumComponent.objects.create(
                            curriculum=cur, component=comps[r["component_code"]], nature=r["nature"],
                            suggested_term=r["suggested_term"] or None)
                    for r in rows(kdir / "prerequisites.csv"):
                        m.Prerequisite.objects.create(item=items[r["component_code"]], required=comps[r["prerequisite_code"]])
                    for r in rows(kdir / "sources.csv"):
                        m.Source.objects.create(curriculum=cur, collected_at=r.pop("collected_at") or None, **r)
                    tdir = curation / inst.slug / "courses" / course.slug / cur.code
                    tracks = {r["slug"]: m.Track.objects.create(curriculum=cur, **r) for r in rows(tdir / "tracks.csv")}
                    for r in rows(tdir / "track-components.csv"):
                        tracks[r["track"]].components.add(comps[r["component_code"]])
        counts = {name: model.objects.count() for name, model in [
            ("instituições", m.Institution), ("cursos", m.Course), ("estruturas", m.Curriculum),
            ("cadeiras", m.Component), ("itens da matriz", m.CurriculumComponent),
            ("pré-requisitos", m.Prerequisite), ("equivalências", m.Equivalence), ("trilhas", m.Track)]}
        self.stdout.write(", ".join(f"{v} {k}" for k, v in counts.items()))
