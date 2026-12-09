# Dados curriculares

Base aberta de estruturas curriculares de cursos de graduação no Brasil: instituições, cursos, cadeiras, pré-requisitos e equivalências, com a fonte de cada informação.

Hoje: **UFC**, 121 cursos de graduação (todos os campi): 120 com pré-requisitos oficiais e 1 com pré-requisitos sugeridos (`curation/`). Os cursos de Fortaleza ficam no campus da sua unidade (Pici, Benfica ou Porangabuçu).

## Organização

```
data/                                 dados oficiais, tirados de fontes públicas
├── institutions.csv                  instituições
└── <instituição>/
    ├── campuses.csv                  campi
    ├── components.csv                catálogo de cadeiras (código, nome, horas, tipo)
    ├── equivalences.csv              equivalências entre cadeiras
    ├── courses.csv                   cursos
    └── courses/<curso>/
        ├── curricula.csv             estruturas curriculares do curso (horas e semestres)
        └── <estrutura>/
            ├── components.csv        a matriz: cadeira, natureza, semestre sugerido
            ├── prerequisites.csv     pré-requisitos dentro desta estrutura
            └── sources.csv           de onde veio cada parte e quando foi coletada
curation/                             o que NÃO é oficial: montado por nós
extractor/                            a ferramenta que coleta e valida (veja extractor/README.md)
└── <instituição>/courses/<curso>/<estrutura>/
    ├── tracks.csv                    trilhas sugeridas a partir das optativas
    ├── track-components.csv
    ├── prerequisites.csv             pré-requisitos inferidos, só quando o curso não tem fonte oficial
    └── sources.csv                   como foram inferidos
```

- CSV em UTF-8, separado por vírgula, com cabeçalho.
- Pré-requisitos em `curation/` **não são oficiais**: saem dos pares das mesmas cadeiras em outros cursos da base
  (`courses_supporting` diz em quantos) e devem ser mostrados como sugestão. São substituídos pelos de `data/`
  quando o PPC do curso for publicado.
- Os identificadores nunca mudam: o slug da instituição e do curso, o código da estrutura e o código da cadeira (o mesmo que a instituição usa).
- Uma estrutura curricular nova é uma pasta nova; as antigas ficam, com `current` = `false`.
- O pré-requisito é da cadeira **dentro da estrutura**: a mesma cadeira pode exigir coisas diferentes em cursos diferentes.

### Valores fixos

| Campo | Valores |
|---|---|
| `category` | `FEDERAL`, `STATE`, `MUNICIPAL`, `PRIVATE` |
| `organization` | `UNIVERSITY`, `FEDERAL_INSTITUTE`, `UNIVERSITY_CENTER`, `COLLEGE` |
| `degree` | `BACHELOR`, `LICENTIATE`, `TECHNOLOGIST` |
| `modality` | `IN_PERSON`, `DISTANCE`, `BLENDED` |
| `shift` | `MORNING`, `AFTERNOON`, `EVENING`, `FULL_TIME` |
| `kind` | `DISCIPLINE`, `ACTIVITY` |
| `activity_type` (só atividade) | `FINAL_PROJECT`, `INTERNSHIP`, `COMPLEMENTARY`, `EXTENSION` |
| `nature` | `MANDATORY`, `ELECTIVE` (`suggested_term` vazio = optativa sem semestre) |
| equivalência | linhas com o mesmo `alternative` são exigidas juntas |

Nas horas de `curricula.csv`: `mandatory_hours` + `elective_min_hours` + `activity_hours` = `total_min_hours`.

## Como usar

Cada versão é uma tag (`v2026.12`). Os arquivos de uma versão podem ser lidos direto pela CDN do jsDelivr:

```
https://cdn.jsdelivr.net/gh/alex-candido/dados-curriculares@<versão>/data/institutions.csv
```

Em análise, o DuckDB lê os CSVs direto: `SELECT * FROM 'data/ufc/components.csv'`.

## Fontes e qualidade

Cada estrutura tem um `sources.csv`. Quando a fonte de uma parte não foi registrada, isso está escrito nele: é um ponto a reconferir.

## Licença

Dados sob [CC BY 4.0](LICENSE); o código do `extractor/`, sob MIT. Cite como: "dados-curriculares (github.com/alex-candido/dados-curriculares)".

Quem usa: [Integra Universidade](https://integra-universidade.vercel.app), planejador de curso.
