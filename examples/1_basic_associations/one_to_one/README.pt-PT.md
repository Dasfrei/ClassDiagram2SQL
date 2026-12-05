# Associação 1:1

Person e Passport com multiplicidade 1 nos dois extremos.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- A chave estrangeira `FK_PERSON_ID_CARD` fica em Passport com `unique`.
- Avisos esperados (1): `[PK Added]` (`PASSPORT_ID`).
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
