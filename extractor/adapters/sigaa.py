#!/usr/bin/env python3
"""Relatório público da estrutura curricular no SIGAA (sem login) e conferência com o seed.

A instituição é o slug em extractor/institutions.csv, que diz o endereço do SIGAA dela.

  python3 sigaa.py <instituição> courses [filtro]                      cursos de graduação e o id de cada um
  python3 sigaa.py <instituição> report <id-do-curso> <estrutura> <saida.md>   baixa o relatório
  python3 sigaa.py ufc check <curso-slug> <estrutura> <relatorio.md>   confere o seed contra o relatório (só UFC)

O relatório público traz código, nome, carga horária, natureza e semestre. Não traz pré-requisitos:
esses vêm do PPC ou do PDF da coordenação (ver README.md).
O check lê o seed do Integra Universidade em SEED_DIR (padrão: ../integra-universidade/backend/src/main/resources/seed, pasta irmã do repositório).
"""
import csv
import html
import os
import http.cookiejar
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

HOST = ""
BASE = ""


def use(institution):
    global HOST, BASE
    with open(Path(__file__).resolve().parents[1] / "institutions.csv", encoding="utf-8") as f:
        row = next((r for r in csv.DictReader(f) if r["slug"] == institution and r["system"] == "sigaa"), None)
    if not row:
        sys.exit(f"instituição {institution} não está em extractor/institutions.csv com o sistema sigaa")
    HOST = row["base_url"]
    BASE = HOST + "/sigaa/public/curso/"
SEED = Path(os.environ.get("SEED_DIR", Path(__file__).resolve().parents[3] / "integra-universidade/backend/src/main/resources/seed"))
ACTIVITY_PREFIXES = ("ECT", "EXT", "ATV")


def opener():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", "Mozilla/5.0 (dados-curriculares extractor)")]
    return op


def get(op, url, data=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    return op.open(url, body, timeout=60).read().decode("latin-1")


def text_lines(page):
    page = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    page = re.sub(r"(?i)<br\s*/?>|</(tr|p|div|h\d|li|table|caption)>", "\n", page)
    page = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return [re.sub(r"\s+", " ", line).strip() for line in page.split("\n") if line.strip()]


def list_courses(term=""):
    page = get(opener(), BASE + "lista.jsf?nivel=G&aba=p-graduacao")
    found = []
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        link = re.search(r'portal\.jsf\?id=(\d+)', row)
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", row)]
        if link and cells and term.lower() in " ".join(cells).lower():
            found.append({"id": link.group(1), "name": cells[0], "detail": cells[1] if len(cells) > 1 else ""})
    return found


def courses(term=""):
    for c in list_courses(term):
        print(f"{c['id']:>10}  {c['name']}  ({c['detail']})")


def ppc(course_id, out):
    page = get(opener(), f"{BASE}ppp.jsf?lc=pt_BR&id={course_id}")
    link = re.search(r'class="download"\s+href="([^"]+)"', page)
    if not link:
        return False
    url = HOST + re.sub(r"\s+", "", html.unescape(link.group(1)))
    request = urllib.request.Request(url, headers={"User-Agent": "dados-curriculares extractor"})
    with urllib.request.urlopen(request, timeout=120) as response:
        Path(out).write_bytes(response.read())
    return True


def list_curricula(course_id):
    page = get(opener(), f"{BASE}curriculo.jsf?lc=pt_BR&id={course_id}")
    codes = []
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        if "Relat&oacute;rio da Estrutura Curricular" in row:
            text = html.unescape(re.sub(r"<[^>]+>", " ", row))
            code = (re.search(r"Detalhes da Estrutura Curricular\s+([^,\s]+)", text)
                    or re.search(r"(?<![\d.])(\d{4}\.\d+)(?![\d])", text))
            if code and code.group(1) not in codes:
                codes.append(code.group(1))
    return codes


def report(course_id, curriculum, out):
    op = opener()
    page = get(op, f"{BASE}curriculo.jsf?lc=pt_BR&id={course_id}")
    state = re.search(r'id="javax.faces.ViewState" value="([^"]+)"', page).group(1)
    # cada linha da lista tem o código da estrutura e o link "Relatório da Estrutura Curricular"
    params = None
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        if re.search(rf"(?<![\d.]){re.escape(curriculum)}(?![\d])", html.unescape(re.sub(r"<[^>]+>", " ", row))):
            link = re.search(r"title=\"Relat&oacute;rio da Estrutura Curricular\"[^>]*", row)
            old = link and re.search(r"jsfcljs\(document\.forms\['([^']+)'\],'([^']+)'", link.group(0))
            new = link and re.search(r"jsfcljs\(document\.getElementById\('([^']+)'\),\{([^}]*)\}", link.group(0))
            if old:
                form, params = old.group(1), old.group(2).split(",")
                break
            if new:
                form, params = new.group(1), [x for pair in re.findall(r"'([^']*)':'([^']*)'", new.group(2)) for x in pair]
                break
    if not params:
        sys.exit(f"estrutura {curriculum} não encontrada na lista do curso {course_id}")
    action = re.search(rf'<form[^>]*(?:id|name)="{re.escape(form)}"[^>]*action="([^"]+)"', page).group(1)
    data = dict(zip(params[0::2], params[1::2]))
    data.update({form: form, "javax.faces.ViewState": state})
    lines = text_lines(get(op, HOST + action, data))
    start = next(i for i, l in enumerate(lines) if l.startswith("Código:"))
    end = next((i for i, l in enumerate(lines) if l.startswith("<< Voltar")), len(lines))
    body = [l for l in lines[start:end] if not l.startswith("Componente Curricular")]
    Path(out).write_text(
        f"# SIGAA UFC: Relatório da Estrutura Curricular {curriculum}\n\n"
        f"Página pública, sem login: {BASE}curriculo.jsf?lc=pt_BR&id={course_id}, depois "
        f"\"Relatório da Estrutura Curricular\" da estrutura {curriculum}. Gerado por sigaa.py.\n"
        "O relatório público não traz pré-requisitos.\n\n```\n" + "\n".join(body) + "\n```\n", encoding="utf-8")
    count = len(parse(out))
    print(f"{out}: {count} componentes")
    return count


def parse(path):
    components, term = {}, None
    # a natureza pode vir na mesma linha da cadeira ou na seguinte
    text = re.sub(r"(\d+h)\n(Obrigatória|Optativa)\b", r"\1 \2", Path(path).read_text(encoding="utf-8"))
    for line in text.splitlines():
        if m := re.match(r"(\d+)º Período", line):
            term = int(m.group(1))
        elif m := re.match(r"([A-Z]+\d+) - (.+?) - (\d+)h (Obrigatória|Optativa)$", line):
            components[m.group(1)] = dict(name=m.group(2), hours=int(m.group(3)),
                                          nature="MANDATORY" if m.group(4) == "Obrigatória" else "ELECTIVE", term=term)
    return components


def read(name):
    with open(SEED / name, encoding="utf-8") as f:
        return list(csv.DictReader((l for l in f if not l.startswith("#")), delimiter=";"))


def plain(text):
    return re.sub(r"\W+", " ", unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode().lower()).strip()


def check(course, curriculum, path):
    official = parse(path)
    catalog = {r["code"]: r for r in read("components.csv")}
    items = {r["component_code"]: r for r in read("curriculum-components.csv")
             if r["course_slug"] == course and r["curriculum_code"] == curriculum}
    problems = []
    for code in sorted(official.keys() - items.keys()):
        problems.append(f"falta no seed: {code} {official[code]['name']}")
    for code in sorted(items.keys() - official.keys()):
        problems.append(f"no seed, mas não no SIGAA: {code} {catalog.get(code, {}).get('name', '')}")
    for code in sorted(official.keys() & items.keys()):
        o, item, comp = official[code], items[code], catalog[code]
        if int(comp["workload_hours"]) != o["hours"]:
            problems.append(f"horas de {code}: seed {comp['workload_hours']}, SIGAA {o['hours']}")
        if item["nature"] != o["nature"]:
            problems.append(f"natureza de {code}: seed {item['nature']}, SIGAA {o['nature']}")
        seed_term = int(item["suggested_term"]) if item["suggested_term"] else None
        if o["nature"] == "MANDATORY" and seed_term not in (o["term"], None) and comp["kind"] == "DISCIPLINE":
            problems.append(f"semestre de {code}: seed {seed_term}, SIGAA {o['term']}")
        if plain(comp["name"]) != plain(o["name"]):
            problems.append(f"nome de {code}: seed \"{comp['name']}\", SIGAA \"{o['name']}\"")
    print(f"{course} {curriculum}: SIGAA {len(official)} componentes, seed {len(items)}")
    print("\n".join(problems) if problems else "seed confere com o SIGAA")
    return not problems


if __name__ == "__main__":
    institution, command, *args = sys.argv[1:] if len(sys.argv) > 2 else ["", "help"]
    if command != "help":
        use(institution)
    if command == "courses":
        courses(*args)
    elif command == "ppc" and len(args) == 2:
        print("baixado" if ppc(*args) else "o curso não tem PPC no SIGAA")
    elif command == "curricula" and len(args) == 1:
        print("\n".join(list_curricula(*args)))
    elif command == "report" and len(args) == 3:
        report(*args)
    elif command == "check" and len(args) == 3:
        sys.exit(0 if check(*args) else 1)
    else:
        print(__doc__)
