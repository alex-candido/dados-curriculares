import csv
import re
import unicodedata
from pathlib import Path

SMALL = {"a", "à", "às", "ao", "aos", "as", "com", "da", "das", "de", "do", "dos", "e", "em", "na", "nas", "no", "nos",
         "o", "os", "para", "por"}
ROMAN = re.compile(r"^(I|II|III|IV|V|VI|VII|VIII|IX|X)$")
DEGREES = {"BACHARELADO": "BACHELOR", "FORMAÇÃO": "BACHELOR", "LICENCIATURA": "LICENTIATE", "TECNOLÓGICO": "TECHNOLOGIST"}
MODALITIES = {"Presencial": "IN_PERSON", "A Distância": "DISTANCE"}
# o integra só tem quatro turnos: tarde e noite conta como noturno; manhã, tarde e noite, como integral
SHIFTS = {"M": "MORNING", "T": "AFTERNOON", "N": "EVENING", "MT": "FULL_TIME", "I": "FULL_TIME", "TN": "EVENING",
          "MN": "FULL_TIME", "MTN": "FULL_TIME"}
ACTIVITIES = [("ESTÁGIO", "INTERNSHIP"), ("ATIVIDADES COMPLEMENTARES", "COMPLEMENTARY"), ("EXTENSÃO", "EXTENSION"),
              ("TRABALHO DE CONCLUSÃO", "FINAL_PROJECT"), ("PROJETO FINAL", "FINAL_PROJECT"), ("TCC", "FINAL_PROJECT")]
CURRICULA = ["code", "current", "total_min_hours", "mandatory_hours", "elective_min_hours", "activity_hours",
             "min_hours_per_term", "max_hours_per_term", "min_semesters", "standard_semesters", "max_semesters"]


def plain(text):
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode().lower()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", plain(text)).strip("-")


def title(name):
    words = name.lower().split()
    def cap(word):
        lead = len(word) - len(word.lstrip("(\"'"))
        return word[:lead] + word[lead:].capitalize()

    return " ".join(w.upper() if ROMAN.match(w.upper()) else w if i and w in SMALL else cap(w)
                    for i, w in enumerate(words))


def classify(name):
    for marker, activity in ACTIVITIES:
        if marker in name.upper():
            return "ACTIVITY", activity
    return "DISCIPLINE", ""


def read_header(text):
    lines = [line.strip() for line in text.splitlines()]

    def after(label, start=0):
        i = lines.index(label, start)
        return lines[i + 1], i

    def number(label, start=0):
        value, i = after(label, start)
        return int(value.rstrip(",")), i

    parts = [p.strip() for p in after("Matriz Curricular:")[0].split(" - ")]
    at = next(i for i, p in enumerate(parts) if p in MODALITIES)
    name, city, modality, shift, degree = " - ".join(parts[:at - 1]), parts[at - 1], parts[at], parts[-2], parts[-1]
    _, prazos = after("Prazos em Períodos Letivo:")
    return dict(
        code=after("Código:")[0], name=name, city=city,
        modality=MODALITIES.get(modality, modality), shift=SHIFTS.get(shift, shift), degree=DEGREES.get(degree, "LICENTIATE" if degree.startswith("LICENCIATURA") else degree),
        total_min_hours=number("TotalMínima")[0], elective_min_hours=number("Optativas Mínima")[0],
        min_semesters=number("Mínimo", prazos)[0], standard_semesters=number("Médio", prazos)[0],
        max_semesters=number("Máximo", prazos)[0])


def rows(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build(repo, institution, header, items, url, collected_at, current, campus=None, prerequisites=None,
          prereq_source=None):
    base = Path(repo) / "data" / institution
    errors, warnings = [], []
    slug = slugify(header["name"])
    given = bool(campus)
    if not given:
        campuses = [c["slug"] for c in rows(base / "campuses.csv") if plain(c["city"]) == plain(header["city"])]
        campus = campuses[0] if len(campuses) == 1 else ""
    if not campus:
        errors.append(f"nenhum campus único em {header['city']} no campuses.csv; cadastre o campus antes")
    course = next((c for c in rows(base / "courses.csv") if c["slug"] == slug), None)
    if campus and not course and not given:
        warnings.append(f"campus {campus} deduzido pela cidade ({header['city']}); o relatório não diz o campus, confira")
    if course and campus and course["campus"] != campus:
        errors.append(f"o slug {slug} já é de um curso de outro campus ({course['campus']})")
    cdir = base / "courses" / slug
    existing_curricula = rows(cdir / "curricula.csv")
    if any(c["code"] == header["code"] for c in existing_curricula):
        errors.append(f"a estrutura {header['code']} de {slug} já está em data/; atualizar estruturas existentes fica para depois")
    if current and any(c.get("current") == "true" for c in existing_curricula):
        warnings.append("já existe outra estrutura marcada como atual neste curso; ajuste o curricula.csv")

    catalog = {c["code"]: c for c in rows(base / "components.csv")}
    new_components, mandatory, activity = [], 0, 0
    for code, item in items.items():
        kind, activity_type = classify(item["name"])
        known = catalog.get(code)
        if known:
            kind = known["kind"]
            if int(known["workload_hours"]) != item["hours"]:
                warnings.append(f"{code}: {known['workload_hours']}h em data/, {item['hours']}h no SIGAA")
            if plain(known["name"]).split() != plain(item["name"]).split():
                warnings.append(f"{code}: nome \"{known['name']}\" em data/, \"{item['name']}\" no SIGAA")
        else:
            new_components.append(dict(code=code, name=title(item["name"]), workload_hours=item["hours"],
                                       kind=kind, activity_type=activity_type))
        if item["nature"] == "MANDATORY":
            if kind == "ACTIVITY":
                activity += item["hours"]
            else:
                mandatory += item["hours"]

    curriculum = dict(code=header["code"], current="true" if current else "false",
                      total_min_hours=header["total_min_hours"], mandatory_hours=mandatory,
                      elective_min_hours=header["elective_min_hours"], activity_hours=activity,
                      min_hours_per_term="", max_hours_per_term="", min_semesters=header["min_semesters"],
                      standard_semesters=header["standard_semesters"], max_semesters=header["max_semesters"])
    total = mandatory + header["elective_min_hours"] + activity
    if total != header["total_min_hours"]:
        warnings.append(f"horas não fecham: {mandatory} + {header['elective_min_hours']} + {activity} = {total}, "
                        f"o relatório diz {header['total_min_hours']}")
    if not prerequisites:
        warnings.append("pré-requisitos: o relatório não traz; adicione pelo PPC do curso")
    warnings.append("carga horária mínima e máxima por semestre: o relatório não traz; ficam em branco")

    return dict(
        slug=slug, campus=campus, errors=errors, warnings=warnings, new_components=new_components,
        curriculum=curriculum,
        course=None if course else dict(campus=campus, slug=slug, name=title(header["name"]), degree=header["degree"],
                                        modality=header["modality"], shift=header["shift"]),
        items=[dict(component_code=code, nature=i["nature"], suggested_term=i["term"] or "") for code, i in items.items()],
        prerequisites=[dict(component_code=a, prerequisite_code=b) for a, b in sorted(prerequisites or [])],
        sources=[dict(scope="components", description="Relatório da Estrutura Curricular (SIGAA)", url=url,
                      collected_at=collected_at, notes="Coletado pelo workbench"),
                 prereq_source if prerequisites else
                 dict(scope="prerequisites", description="Não coletados", url="", collected_at=collected_at,
                      notes="O relatório público não traz pré-requisitos; adicionar pelo PPC do curso")])


def append(path, fields, new_rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if fresh:
            w.writeheader()
        w.writerows(new_rows)


def write(repo, institution, result):
    if result["errors"]:
        raise ValueError("; ".join(result["errors"]))
    base = Path(repo) / "data" / institution
    cdir = base / "courses" / result["slug"]
    kdir = cdir / result["curriculum"]["code"]
    append(base / "components.csv", ["code", "name", "workload_hours", "kind", "activity_type"], result["new_components"])
    if result["course"]:
        append(base / "courses.csv", ["campus", "slug", "name", "degree", "modality", "shift"], [result["course"]])
    append(cdir / "curricula.csv", CURRICULA, [result["curriculum"]])
    append(kdir / "components.csv", ["component_code", "nature", "suggested_term"], result["items"])
    append(kdir / "prerequisites.csv", ["component_code", "prerequisite_code"], result["prerequisites"])
    append(kdir / "sources.csv", ["scope", "description", "url", "collected_at", "notes"], result["sources"])


def add_prerequisites(repo, institution, slug, code, pairs, source):
    kdir = Path(repo) / "data" / institution / "courses" / slug / code
    if rows(kdir / "prerequisites.csv") or not pairs:
        return False
    append(kdir / "prerequisites.csv", ["component_code", "prerequisite_code"],
           [dict(component_code=a, prerequisite_code=b) for a, b in sorted(pairs)])
    sources = [r for r in rows(kdir / "sources.csv") if r["scope"] != "prerequisites"] + [source]
    (kdir / "sources.csv").unlink()
    append(kdir / "sources.csv", ["scope", "description", "url", "collected_at", "notes"], sources)
    return True
