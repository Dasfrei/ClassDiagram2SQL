# Composição e entidade fraca

Building compõe Floor, que compõe Room (composição em cadeia).

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- A composição gera `on delete cascade`. Cada parte é entidade fraca: a chave primária inclui a chave do todo e um número de sequência injetado (`FLOOR_SEQUENCE_NUMBER`, `ROOM_SEQUENCE_NUMBER`).
- Avisos esperados (2): `[Weak Entity]` para Floor e para Room.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
