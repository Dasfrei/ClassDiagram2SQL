# Modelo mínimo: associação 1:N

Três classes (Customer, Employee, Contract). Contract tem multiplicidade `*` face a Customer e a Employee, que têm `1`. A chave estrangeira fica no lado N.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Dialetos: MySQL/MariaDB (`output.sql`) e ANSI (`output_ansi.sql`). Diferem nos tipos e na coluna automática (`auto_increment` vs `generated always as identity`).
- Avisos esperados (1): `[PK Added]`, porque Contract não tem atributo `pk_` e o motor injeta `CONTRACT_ID`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`
- `output_ansi.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
