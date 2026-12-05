# Simple inheritance

Vehicle is the superclass of Car.

Tool: SAP Signavio (`model.xml`).

## Result

- Car uses the primary key of Vehicle (`LICENSE_PLATE`), which is also a foreign key.
- Report: `[Clean Audit]`, no interventions.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
