# Herança múltipla

Worker e Student são classes sem relação entre si; WorkingStudent herda de ambas.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- WorkingStudent obtém a chave primária de Student (`NUMBER`, também chave estrangeira) e recebe uma segunda chave estrangeira, `FK_WORKER_ID`, para Worker.
- Relatório: `[Clean Audit]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
