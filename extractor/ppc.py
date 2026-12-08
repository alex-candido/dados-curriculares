"""Pré-requisitos a partir do texto da tabela da matriz curricular de um PPC.

Cada linha da tabela é reconhecida por uma sequência de números (créditos e horas): o que vem antes identifica a
cadeira, e o que vem depois são os pré-requisitos. A cadeira da linha e os
pré-requisitos são casados com as cadeiras do relatório do SIGAA pelo código ou, quando o PPC traz código antigo ou
nenhum, pelo nome.
"""
import re
import unicodedata

CODE = re.compile(r"\b[A-Z]{2,4}\d{3,4}[A-Z]?\b")
ROW = re.compile(r"^(?:\d{1,2}\s+)?(.+?)\s+(?:\d{1,3}\s+){1,6}\d{1,3}\b\s*(.*)$")


def norm(text):
    text = unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def names_in(text, names):
    found, padded = [], f" {norm(text)} "
    for name in sorted(names, key=len, reverse=True):
        if f" {name} " in padded:
            found.append(names[name])
            padded = padded.replace(f" {name} ", " | ")
    return found


def prerequisites(text, own, components, names, alias):
    codes = {alias.get(c, c) for c in CODE.findall(text)} & set(components)
    found = codes | set(names_in(CODE.sub(" ", text), names))
    return found - {own}


def identify(left, rest, components, names, alias):
    codes = [alias.get(c, c) for c in CODE.findall(left)]
    own = next((c for c in codes if c in components), None) or next(iter(names_in(CODE.sub(" ", left), names)), None)
    if not own:
        own = next((c for c in reversed(CODE.findall(rest)) if c in components), None)
    return own


def extract(lines, components):
    names = {norm(c["name"]): code for code, c in components.items()}
    rows = [(line.strip(), ROW.match(line.strip())) for line in lines]
    alias = {}
    for _, row in rows:
        if row:
            left, rest = row.groups()
            own = identify(left, rest, components, names, {})
            for old in CODE.findall(left):
                if own and old not in components:
                    alias[old] = own
    result, current = {}, None
    for line, row in rows:
        if row:
            left, rest = row.groups()
            current = identify(left, rest, components, names, alias)
            if current:
                result.setdefault(current, set()).update(prerequisites(rest, current, components, names, alias))
        elif current:
            found = prerequisites(line, current, components, names, alias)
            if found and len(line) < 90:
                result[current].update(found)
            else:
                current = None
    return result


def check(result, components):
    problems = []
    for code, required in result.items():
        for r in required:
            term, rterm = components[code].get("term"), components[r].get("term")
            if term and rterm and rterm >= term:
                problems.append(f"{code} exige {r}, que fica no {rterm}º semestre (não antes do {term}º)")
    state = {}

    def visit(code, path):
        state[code] = "visiting"
        for r in result.get(code, ()):
            if state.get(r) == "visiting":
                problems.append(f"ciclo: {' → '.join(path + [code, r])}")
            elif r not in state:
                visit(r, path + [code])
        state[code] = "done"

    for code in result:
        if code not in state:
            visit(code, [])
    return problems
