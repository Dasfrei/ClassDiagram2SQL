# Error: missing multiplicity, BOUML

Derived from the BOUML association class example: the multiplicity of one end of the Course to Degree association was removed.

Tool: BOUML (`model.xmi`).

## Result

- Expected result: model rejected; see `error.txt`. There is no SQL or audit report.
- Reason: multiplicities are mandatory at both ends, also in BOUML models.

## Files

- `error.txt`
- `model.xmi`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
