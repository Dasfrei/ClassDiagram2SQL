# Modelo BOUML com N:M, 1:N e classe de associação

Student e Course (N:M), Course e Degree (1:N) e a classe de associação AcademicYear, exportados em XMI 2.x (UML 2.1).

Ferramenta: BOUML (`model.xmi`).

## Resultado

- Avisos esperados (6): `[BOUML Merge]` (1 pacote, 4 classes), `[Table Added]` (`STUDENT_COURSE`), `[Fields Merged]` (AcademicYear está numa relação 1:N, por isso não gera tabela e o atributo passa para Course) e três `[PK Added]` (Student, Course, Degree).
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xmi`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
