# Herança em vários níveis

Cadeia de três níveis: Animal, Mammal, Dog.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Dog referencia Mammal, que referencia Animal; a chave primária `ID` é propagada ao longo da cadeia.
- Relatório: `[Clean Audit]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
