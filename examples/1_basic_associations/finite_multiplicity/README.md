# Finite multiplicity

Project and Task with multiplicities `1` and `2..5`.

Tool: SAP Signavio (`model.xml`).

## Result

- The relationship is mapped as 1:N, with the foreign key on Task.
- Expected warnings (1): `[Bounds Not Enforced]`. The numeric bounds are not enforced by the database; exact counts must be validated in the application.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
