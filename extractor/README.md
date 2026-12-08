# Extractor

Ferramenta que coleta as estruturas curriculares das fontes públicas e gera os CSVs de `data/`. Veio do antigo repositório `curriculum-crawler`, que fica arquivado como registro de como os 3 primeiros cursos da UFC foram montados.

**Regra:** toda mudança em `data/` passa por esta ferramenta, que confere e valida antes do PR. O repositório só aceita mudanças por PR aprovado pelo mantenedor.

## Hoje

Um adaptador por sistema; cada instituição é uma linha em `institutions.csv` (slug, sistema, endereço).

`adapters/sigaa.py`, para o SIGAA. Em 08/12/2026, a lista pública de cursos respondeu em 18 instituições:
UFC, UFRN, UFPB, UFCG, UFPE, UFBA, UFAL, UFS, UFCA, UFERSA, UFDPar, UFOPA, UNIFAP, UNIFESSPA, UFRR, UNIR, UnB e UFSJ.
A UFMA ficou de fora: a página responde, mas a lista vem vazia.

```bash
python3 extractor/adapters/sigaa.py unb courses engenharia                     # cursos e o id de cada um no SIGAA
python3 extractor/adapters/sigaa.py ufc report 2103424 2024.1 .cache/ufc/eng-comp-2024.1.md   # relatório público da estrutura
python3 extractor/adapters/sigaa.py ufc check engenharia-de-computacao 2024.1 .cache/ufc/eng-comp-2024.1.md
```

O `report` só foi testado na UFC; nas outras, a lista de cursos funciona, e o relatório ainda precisa ser conferido.

- O relatório público traz código, nome, horas, natureza e semestre, mas **não traz pré-requisitos**: até aqui eles vieram do PPC ou do PDF da coordenação.
- O `check` ainda compara com o seed do Integra Universidade; vai passar a comparar com `data/`.
- Documentos baixados (PDFs, páginas) ficam em `.cache/`, fora do git: no repositório vai só a URL, no `sources.csv`.

## Planejado

| Etapa | O que faz |
|---|---|
| `discover` | lista cursos e estruturas de uma instituição |
| `collect` | coleta uma estrutura pelo adaptador do sistema dela |
| `build` | monta os CSVs no formato de `data/`, com o `sources.csv` |
| `validate` | formato, horas que fecham, pré-requisitos sem ciclo, códigos que existem |
| `diff` | o que muda em relação ao que já está em `data/` |
| `publish` | cria a branch e envia; o PR é aberto e aprovado pelo mantenedor |

Adaptadores: SIGAA (com os pré-requisitos pela busca pública de componentes), dados abertos (CSV, CKAN) e documento (PDF do PPC, com revisão).

## `.cache/`: não apague

Os relatórios e os PPCs baixados ficam em `.cache/<instituição>/` (fora do git). São a matéria-prima: reprocessar
não exige baixar de novo, e o sistema de origem pode mudar ou tirar arquivos do ar. Cuidado com `git clean -fdx`,
que apaga tudo o que o git ignora. Faça cópia de segurança dessa pasta se for reinstalar ou clonar de novo.
O banco do workbench (`.cache/workbench.sqlite3`) é o único arquivo que se recria sozinho.
