# BOUML model with N:M, 1:N and association class

Student and Course (N:M), Course and Degree (1:N) and the association class AcademicYear, exported as XMI 2.x (UML 2.1).

Tool: BOUML (`model.xmi`).

## Result

- Expected warnings (6): `[BOUML Merge]` (1 package, 4 classes), `[Table Added]` (`STUDENT_COURSE`), `[Fields Merged]` (AcademicYear sits on a 1:N relationship, so it creates no table and its attribute moves to Course) and three `[PK Added]` (Student, Course, Degree).
- Expected errors: none.

## Files

- `audit_report.txt`
- `model.xmi`
- `output.sql`

The generated files are produced by `python scripts/run_examples.py --write`. The `Generated On` line changes on every run.

Portuguese version: [README.pt-PT.md](README.pt-PT.md).
