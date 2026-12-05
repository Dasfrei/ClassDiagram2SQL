# Association class on a 1:N relationship

Doctor and Patient in a 1:N relationship, with the association class Appointment (attribute `appointment_date`).

Tool: SAP Signavio (`model.xml`).

## Result

- No table is created for Appointment: `APPOINTMENT_DATE` is added to Patient, next to the foreign key.
- Expected warnings (1): `[Fields Merged]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
