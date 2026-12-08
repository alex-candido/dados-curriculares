"""Pré-requisitos a partir do texto da tabela da matriz curricular de um PPC.

Cada linha da tabela é reconhecida pela natureza seguida das horas ("Obrig 64 64 0 0 0"). A cadeira da linha e os
pré-requisitos são casados com as cadeiras do relatório do SIGAA pelo código ou, quando o PPC traz código antigo ou
nenhum, pelo nome.
"""
import re
import unicodedata

CODE = re.compile(r"\b[A-Z]{2,4}\d{3,4}[A-Z]?\b")
ROW = re.compile(r"^(?:\d{1,2}\s+)?(.+?)\s+(?:Obrigat\w*|Obrig\.?|Optativ\w*|Opt\.?|OB|OP)\s+(?:\d+\s+){0,6}\d+\s*(.*)$")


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


def prerequisites(text, own, components, names):
    codes = {c for c in CODE.findall(text) if c in components}
    found = codes | set(names_in(CODE.sub(" ", text), names))
    return found - {own}


def extract(lines, components):
    names = {norm(c["name"]): code for code, c in components.items()}
    result, current = {}, None
    for line in lines:
        line = line.strip()
        row = ROW.match(line)
        if row:
            left, rest = row.groups()
            codes = [c for c in CODE.findall(left) if c in components]
            current = codes[0] if codes else next(iter(names_in(CODE.sub(" ", left), names)), None)
            if current:
                result.setdefault(current, set()).update(prerequisites(rest, current, components, names))
        elif current:
            found = prerequisites(line, current, components, names)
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
