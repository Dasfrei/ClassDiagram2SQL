# Unary N:M association

Person associated with itself with `*` at both ends (role names follower and followed).

Tool: SAP Signavio (`model.xml`).

## Result

- Junction table `PERSON_PERSON`, with a composite primary key made of `FK_FOLLOWER_PERSON_ID` and `FK_FOLLOWED_PERSON_ID`.
- Expected warnings (2): `[Recursive FK]` and `[Table Added]`.
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xml`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
