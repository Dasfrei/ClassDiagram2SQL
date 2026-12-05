# Composição com identidade composta

Company compõe Department (que tem chave própria, `abbreviation`), e Department compõe Sector (sem chave própria).

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Department mantém a chave própria e passa a ter a chave primária composta `(FK_COMPANY_TAX_ID, ABBREVIATION)`.
- Sector é entidade fraca: chave composta com a de Department e um número de sequência injetado.
- Avisos esperados (2): `[Composite Identity]` e `[Weak Entity]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
