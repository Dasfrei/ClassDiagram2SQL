# N:M association with junction table

Student and Course linked by `*` at both ends.

Tool: SAP Signavio (`model.xml`).

## Result

- Expected warnings (1): `[Table Added]`, junction table `STUDENT_COURSE`, whose primary key is made of the two foreign keys.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
