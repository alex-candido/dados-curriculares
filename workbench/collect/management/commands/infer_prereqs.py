import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

sys.path.insert(0, str(settings.REPO_DIR / "extractor"))

import ppc  # noqa: E402


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8"))) if path.exists() else []


class Command(BaseCommand):
    help = ("Infere pré-requisitos de uma estrutura sem fonte oficial a partir dos pares das mesmas cadeiras em outros "
            "cursos de data/, e grava em curation/ (não oficial), com a contagem de cursos que apoiam cada par.")

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("course")
        parser.add_argument("curriculum")

    def handle(self, institution, course, curriculum, **options):
        data = settings.REPO_DIR / "data" / institution
        target = data / "courses" / course / curriculum
        items = {r["component_code"]: r for r in read(target / "components.csv")}
        if not items:
            self.stderr.write(f"{course} {curriculum} não está em data/")
            return
        support = defaultdict(Counter)
        for path in (data / "courses").glob("*/*/prerequisites.csv"):
            if path.parent == target:
                continue
            for r in read(path):
                support[r["component_code"]][r["prerequisite_code"]] += 1
        comps = {c: dict(term=int(i["suggested_term"]) if i["suggested_term"] else None) for c, i in items.items()}
        result = {a: {b for b in support[a] if b in items and b != a} for a in items}
        late = {(a, b) for a, bs in result.items() for b in bs
                if comps[a]["term"] and comps[b]["term"] and comps[b]["term"] >= comps[a]["term"]}
        pairs = sorted((a, b, support[a][b]) for a, bs in result.items() for b in bs if (a, b) not in late)
        out = settings.REPO_DIR / "curation" / institution / "courses" / course / curriculum
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "prerequisites.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["component_code", "prerequisite_code", "courses_supporting"])
            w.writerows(pairs)
        with open(out / "sources.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["scope", "description", "url", "collected_at", "notes"])
            w.writerow(["prerequisites", "Inferidos dos outros cursos da base (não oficial)", "", "",
                        "O curso não tem PPC publicado. Cada par aparece com as mesmas cadeiras em outros cursos de "
                        "data/; courses_supporting diz em quantos. Substituir pelos oficiais quando o PPC sair."])
        covered = sum(1 for a in items if result[a] - {b for x, b in late if x == a})
        self.stdout.write(f"{course} {curriculum}: {len(pairs)} pares inferidos para {covered} de {len(items)} cadeiras; "
                          f"{len(late)} descartados por ordem de semestre → curation/")
