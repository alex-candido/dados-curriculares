# Como contribuir

1. Faça um fork e crie uma branch.
2. **Corrigir um dado:** edite o CSV e explique no PR qual é a fonte da correção.
3. **Nova estrutura ou curso:** siga a organização do README e preencha o `sources.csv` (URL, descrição e data da coleta). Sem fonte pública, o dado não entra.
4. **Nova instituição:** acrescente a linha em `data/institutions.csv` e crie a pasta `data/<slug>/`.
5. Abra o PR. Uma estrutura nova da instituição vira uma pasta nova; não reescreva a antiga.

Trilhas e outras sugestões que não vêm de documento oficial ficam em `curation/`, nunca em `data/`.
