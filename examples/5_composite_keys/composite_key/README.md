# Composite primary key referenced by a foreign key

StudentGroup has a composite primary key (`pk_year`, `pk_abbreviation`) and is linked to Student by N:M.

Tool: SAP Signavio (`model.xml`).

## Result

- Junction table `STUDENTGROUP_STUDENT` receives both columns of the StudentGroup key and the Student key, all three in the primary key.
- Expected warnings (1): `[Table Added]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
