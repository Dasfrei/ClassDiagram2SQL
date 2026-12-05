# Diamond inheritance

Person is the superclass of Employee and Customer; ExternalConsultant inherits from both.

Tool: SAP Signavio (`model.xml`).

## Result

- ExternalConsultant has two foreign keys on column `ID`: `FK_EXTERNALCONSULTANT_ID` (to Customer, which is its primary key source) and `FK_EXTERNALCONSULTANT_ID_EMPLOYEE` (to Employee).
- Inheritance foreign keys use `on delete restrict`.
- Report: `[Clean Audit]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
