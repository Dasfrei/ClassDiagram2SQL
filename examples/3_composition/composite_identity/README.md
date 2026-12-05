# Composition with composite identity

Company composes Department (which has its own key, `abbreviation`), and Department composes Sector (no key of its own).

Tool: SAP Signavio (`model.xml`).

## Result

- Department keeps its own key and gets the composite primary key `(FK_COMPANY_TAX_ID, ABBREVIATION)`.
- Sector is a weak entity: composite key with the key of Department plus an injected sequence number.
- Expected warnings (2): `[Composite Identity]` and `[Weak Entity]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
