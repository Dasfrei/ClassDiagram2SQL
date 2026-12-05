# Composition with optional whole

Building composes Room, but the whole has multiplicity `0..1`.

Tool: SAP Signavio (`model.xml`).

## Result

- Room can exist without Building: it keeps its own primary key (`ROOM_ID`, injected) and the foreign key `FK_BUILDING_CODE` is optional, deleted together with the whole (`on delete cascade`).
- Expected warnings (2): `[Optional Whole]` and `[PK Added]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
