# Erro: multiplicidade inválida

Derivado do exemplo mínimo 1:N: a multiplicidade `1` de um dos extremos de uma associação foi alterada para `x`.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Resultado esperado: modelo recusado; ver `error.txt`.
- Motivo: só são aceites números, `*` e intervalos `min..max` com máximo maior ou igual a 1.

## Ficheiros

- `error.txt`
- `model.xml`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
