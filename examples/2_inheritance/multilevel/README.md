# Multilevel inheritance

Chain of three levels: Animal, Mammal, Dog.

Tool: SAP Signavio (`model.xml`).

## Result

- Dog references Mammal, which references Animal; the primary key `ID` is propagated down the chain.
- Report: `[Clean Audit]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
