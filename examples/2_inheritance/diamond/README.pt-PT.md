# Herança em diamante

Person é a superclasse de Employee e Customer; ExternalConsultant herda de ambas.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- ExternalConsultant tem duas chaves estrangeiras sobre a coluna `ID`: `FK_EXTERNALCONSULTANT_ID` (para Customer, que é a origem da chave primária) e `FK_EXTERNALCONSULTANT_ID_EMPLOYEE` (para Employee).
- As chaves estrangeiras de herança usam `on delete restrict`.
- Relatório: `[Clean Audit]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
