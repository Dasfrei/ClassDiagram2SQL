# Association class on an N:M relationship

Doctor and Patient linked by `*..*`, with the association class Appointment (attribute `appointment_date`).

Tool: SAP Signavio (`model.xml`).

## Result

- No extra table: Appointment is the junction table, with composite primary key `(FK_DOCTOR_NUMBER, FK_PATIENT_HEALTH_NUMBER)` and the attribute `APPOINTMENT_DATE`.
- Report: `[Clean Audit]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
