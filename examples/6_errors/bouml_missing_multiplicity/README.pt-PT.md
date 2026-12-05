# Erro: multiplicidade em falta, BOUML

Derivado do exemplo BOUML com classe de associação: foi apagada a multiplicidade de um dos extremos da associação entre Course e Degree.

Ferramenta: BOUML (`model.xmi`).

## Resultado

- Resultado esperado: modelo recusado; ver `error.txt`. Não há SQL nem relatório de auditoria.
- Motivo: as multiplicidades são obrigatórias nos dois extremos, também em modelos BOUML.

## Ficheiros

- `error.txt`
- `model.xmi`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
