# Herança simples

Vehicle é a superclasse de Car.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Car usa a chave primária de Vehicle (`LICENSE_PLATE`), que é também chave estrangeira.
- Relatório: `[Clean Audit]`, sem intervenções.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
