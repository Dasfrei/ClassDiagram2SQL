# Associação unária N:M

Person associada a si própria com `*` nos dois extremos (papéis follower e followed).

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Tabela de junção `PERSON_PERSON`, com chave primária composta por `FK_FOLLOWER_PERSON_ID` e `FK_FOLLOWED_PERSON_ID`.
- Avisos esperados (2): `[Recursive FK]` e `[Table Added]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
