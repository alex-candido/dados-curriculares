import base64
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request

from django.conf import settings
from django.core.management.base import BaseCommand

from collect.models import SigaaCurriculum
from collect.sigaa import sigaa

sys.path.insert(0, str(settings.REPO_DIR / "extractor"))

import ppc  # noqa: E402

SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "component_code": {"type": "STRING"}, "prerequisite_codes": {"type": "ARRAY", "items": {"type": "STRING"}}},
    "required": ["component_code", "prerequisite_codes"]}}

PROMPT = """Este PDF tem páginas do Projeto Pedagógico de um curso de graduação. Extraia os pré-requisitos de cada
componente curricular. Use apenas códigos da lista oficial abaixo; se o PPC citar o pré-requisito pelo nome ou por um
código antigo, converta para o código da lista. Não invente: inclua só o que o documento diz. Ignore co-requisitos e
equivalências. Componentes sem pré-requisito podem ficar de fora.

Lista oficial (código - nome - semestre):
{components}"""


class Command(BaseCommand):
    help = "Envia os recortes dos PPCs ao Gemini e grava os pré-requisitos em .cache/<instituição>/prereqs-gemini/."

    def add_arguments(self, parser):
        parser.add_argument("institution")
        parser.add_argument("--only", default="", help="ids do SIGAA separados por vírgula")
        parser.add_argument("--model", default="gemini-2.5-flash")
        parser.add_argument("--full", action="store_true", help="envia o PPC inteiro em vez do recorte")

    def handle(self, institution, only, model, full, **options):
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            self.stderr.write("defina GEMINI_API_KEY no .env do repositório")
            return
        base = settings.CACHE_DIR / institution
        out = base / "prereqs-gemini"
        out.mkdir(exist_ok=True)
        tokens_in = tokens_out = 0
        for crop in sorted((base / ("ppc" if full else "ppc-recortes")).glob("*.pdf")):
            sigaa_id = crop.stem
            if only and sigaa_id not in only.split(","):
                continue
            curricula = SigaaCurriculum.objects.filter(course__institution=institution, course__sigaa_id=sigaa_id,
                                                       collections__ok=True).distinct()
            cur = max(curricula, key=lambda c: c.code)
            comps = sigaa.parse(settings.REPO_DIR / cur.collections.filter(ok=True).first().file)
            target = out / f"{sigaa_id}-{cur.code.replace('/', '-')}.json"
            if target.exists():
                data = json.loads(target.read_text(encoding="utf-8"))
            else:
                listing = "\n".join(f"{c} - {v['name']} - {v['term'] or 'optativa'}" for c, v in comps.items())
                body = {"contents": [{"parts": [
                    {"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(crop.read_bytes()).decode()}},
                    {"text": PROMPT.format(components=listing)}]}],
                    "generationConfig": {"responseMimeType": "application/json", "responseSchema": SCHEMA, "temperature": 0}}
                request = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
                reply = None
                for attempt in range(4):
                    try:
                        with urllib.request.urlopen(request, timeout=600) as response:
                            reply = json.load(response)
                        break
                    except urllib.error.HTTPError as error:
                        if error.code not in (429, 500, 503):
                            raise
                        time.sleep(30 * (attempt + 1))
                if reply is None:
                    self.stderr.write(f"{sigaa_id}: o Gemini não respondeu depois de 4 tentativas; rode de novo depois")
                    continue
                data = {"model": model, "usage": reply.get("usageMetadata", {}),
                        "items": json.loads(reply["candidates"][0]["content"]["parts"][0]["text"])}
                target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            result = {}
            for item in data["items"]:
                if item["component_code"] in comps:
                    result[item["component_code"]] = {c for c in item["prerequisite_codes"] if c in comps} - {item["component_code"]}
            pairs = {(a, b) for a, bs in result.items() for b in bs}
            usage = data["usage"]
            tokens_in += usage.get("promptTokenCount", 0)
            tokens_out += usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
            self.stdout.write(f"{sigaa_id} {cur.course.name[:35]}: {len(pairs)} pares, {len(ppc.check(result, comps))} "
                              f"problemas, tokens {usage.get('promptTokenCount', 0)} entrada / "
                              f"{usage.get('candidatesTokenCount', 0) + usage.get('thoughtsTokenCount', 0)} saída")
            truth = settings.REPO_DIR / "data" / institution / "courses" / "engenharia-de-computacao" / cur.code / "prerequisites.csv"
            if sigaa_id == "2103424" and truth.exists():
                known = {(r["component_code"], r["prerequisite_code"]) for r in csv.DictReader(open(truth, encoding="utf-8"))}
                self.stdout.write(f"   comparado com data/: {len(known)} pares, acertos {len(pairs & known)}, "
                                  f"a mais {len(pairs - known)}, faltando {len(known - pairs)}")
        self.stdout.write(f"total: {tokens_in} tokens de entrada, {tokens_out} de saída")
