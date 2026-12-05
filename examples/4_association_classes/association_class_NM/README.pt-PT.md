# Classe de associação numa relação N:M

Doctor e Patient ligados por `*..*`, com a classe de associação Appointment (atributo `appointment_date`).

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Não há tabela adicional: Appointment é a tabela de junção, com chave primária composta `(FK_DOCTOR_NUMBER, FK_PATIENT_HEALTH_NUMBER)` e o atributo `APPOINTMENT_DATE`.
- Relatório: `[Clean Audit]`.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
