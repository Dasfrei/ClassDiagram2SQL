# Composição com o todo opcional

Building compõe Room, mas o todo tem multiplicidade `0..1`.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Room pode existir sem Building: mantém uma chave primária própria (`ROOM_ID`, injetada) e a chave estrangeira `FK_BUILDING_CODE` é opcional, apagada em conjunto com o todo (`on delete cascade`).
- Avisos esperados (2): `[Optional Whole]` e `[PK Added]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
