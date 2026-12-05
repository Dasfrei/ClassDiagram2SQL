# Multiple inheritance

Worker and Student are unrelated classes; WorkingStudent inherits from both.

Tool: SAP Signavio (`model.xml`).

## Result

- WorkingStudent takes its primary key from Student (`NUMBER`, also a foreign key) and gets a second foreign key, `FK_WORKER_ID`, to Worker.
- Report: `[Clean Audit]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
