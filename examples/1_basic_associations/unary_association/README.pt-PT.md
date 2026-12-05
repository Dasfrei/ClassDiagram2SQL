# Associação unária (recursiva) com nomes de papel

Employee associado a si próprio, com os nomes de papel manager e subordinate.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- A tabela Employee recebe a coluna opcional (`null`) `FK_SUBORDINATE_EMPLOYEE_ID`, que referencia a própria tabela.
- Avisos esperados (1): `[Recursive FK]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
