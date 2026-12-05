# 1:1 association

Person and Passport with multiplicity 1 at both ends.

Tool: SAP Signavio (`model.xml`).

## Result

- The foreign key `FK_PERSON_ID_CARD` goes on Passport with `unique`.
- Expected warnings (1): `[PK Added]` (`PASSPORT_ID`).
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
