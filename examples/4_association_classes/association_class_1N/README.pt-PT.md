# Classe de associação numa relação 1:N

Doctor e Patient numa relação 1:N, com a classe de associação Appointment (atributo `appointment_date`).

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Não é criada tabela para Appointment: `APPOINTMENT_DATE` passa para Patient, junto da chave estrangeira.
- Avisos esperados (1): `[Fields Merged]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
