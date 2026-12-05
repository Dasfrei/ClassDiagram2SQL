# Minimal model: 1:N association

Three classes (Customer, Employee, Contract). Contract has multiplicity `*` towards Customer and Employee, which have `1`. The foreign key goes on the N side.

Tool: SAP Signavio (`model.xml`).

## Result

- Dialects: MySQL/MariaDB (`output.sql`) and ANSI (`output_ansi.sql`). They differ in types and in the automatic column (`auto_increment` vs `generated always as identity`).
- Expected warnings (1): `[PK Added]`, because Contract has no `pk_` attribute and the engine injects `CONTRACT_ID`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`
- `output_ansi.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
