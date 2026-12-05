# Unary (recursive) association with role names

Employee associated with itself, with role names manager and subordinate.

Tool: SAP Signavio (`model.xml`).

## Result

- Table Employee gets the optional (`null`) column `FK_SUBORDINATE_EMPLOYEE_ID`, referencing the table itself.
- Expected warnings (1): `[Recursive FK]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
