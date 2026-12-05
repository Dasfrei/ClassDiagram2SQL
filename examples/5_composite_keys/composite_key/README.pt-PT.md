# Chave primária composta referenciada por chave estrangeira

StudentGroup tem chave primária composta (`pk_year`, `pk_abbreviation`) e liga-se a Student por N:M.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- A tabela de junção `STUDENTGROUP_STUDENT` recebe as duas colunas da chave de StudentGroup e a de Student, as três na chave primária.
- Avisos esperados (1): `[Table Added]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
