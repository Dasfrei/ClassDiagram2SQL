# Associação N:M com tabela de junção

Student e Course ligados por `*` nos dois extremos.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Avisos esperados (1): `[Table Added]`, tabela de junção `STUDENT_COURSE`, cuja chave primária é composta pelas duas chaves estrangeiras.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
