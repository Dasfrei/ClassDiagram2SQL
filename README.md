# ClassDiagram2SQL

**Summary.** ClassDiagram2SQL is a web tool that reads a UML class diagram exported from SAP Signavio (XML) or BOUML (XMI 2.x) and generates the corresponding SQL DDL script for MySQL/MariaDB or ANSI SQL. It validates the model, applies relational mapping rules (keys, N:M junction tables, inheritance, composition, association classes) and produces an audit report listing every automatic decision. It was developed as a master's dissertation project at Iscte - Instituto Universitário de Lisboa.

[Versão em português](README.pt-PT.md)

## Links

- Application: https://classdiagram2sql.vercel.app/

**How to cite:** Freire, D. (2026). *ClassDiagram2SQL — Geração de Código SQL DDL a partir de Diagramas de Classes UML* [Master's dissertation, Iscte – Instituto Universitário de Lisboa].

## What it does

- **Input:** SAP Signavio (`.xml`) or BOUML (`.xmi`, XMI 2.x, UML 2.1).
- **Output dialects:** MySQL/MariaDB or ANSI SQL.
- **Result tabs:** Schema Preview, SQL Code and audit report. Exports: Copy SQL, Download .sql and Download Zip (SQL + audit).
- **Limit:** 2 MB per file (HTTP 413 above that).
- **No persistence:** the uploaded file is stored temporarily and deleted after processing; there is no database.

## Preparing the diagram

Source: the "Quick Guide & Best Practices" in `templates/index.html`.

**Export from SAP Signavio:** open the diagram folder, select the class diagram (only complex classes are supported), Import/Export, Export XML.

**Export from BOUML:** delete removed elements from the tree view too, then Tools, Generate XMI 2.x, and choose UML 2.1.

**Modelling rules**

- **Primary keys:** prefix the attribute with `pk_` (e.g. `pk_nif`). Otherwise the engine may inject a surrogate ID. The code also accepts native marking (BOUML stereotype «primary key», Signavio property `primary key`); mixing both conventions in one model is an error.
- **Multiplicities** are mandatory at both ends (`1`, `*`, `0..1`); they decide where the foreign key goes.
- **Role names:** give distinct role names when there are several lines between the same two classes, or a self-reference.
- **Data types:** standard SQL types. Without a length, `varchar(255)` and `decimal(10,2)` are used; an unknown type becomes `VARCHAR(255)`.
- **1:N, 1:1, N:M:** plain associations. `*` at both ends generates a junction table.
- **Inheritance:** use Generalization; subclasses inherit the parent's primary key.
- **Association classes:** in Signavio, link the class to the association line with an Annotation Edge; in BOUML, use the native `AssociationClass`.
- **Deletes:** Composition (filled diamond) gives `ON DELETE CASCADE`; plain associations give `RESTRICT`.
- **Avoid:** directed associations, dependencies, realizations and interfaces.

## Examples

Each folder in [`examples/`](examples/) has one model file: `model.xml` (SAP Signavio) or `model.xmi` (BOUML). Upload it in the app with the matching tool to see the result. The last column lists the warnings that the audit report shows, or the error when the model is rejected.

| Example | What it shows | Expected result |
|---|---|---|
| [1_basic_associations/minimal_1N](examples/1_basic_associations/minimal_1N) | Customer, Employee and Contract; Contract has `*` towards both, so the foreign keys go on Contract. | `[PK Added]` |
| [1_basic_associations/one_to_one](examples/1_basic_associations/one_to_one) | Person and Passport, 1:1; the foreign key on Passport is `unique`. | `[PK Added]` |
| [1_basic_associations/many_to_many](examples/1_basic_associations/many_to_many) | Student and Course with `*` at both ends; junction table `STUDENT_COURSE`. | `[Table Added]` |
| [1_basic_associations/unary_association](examples/1_basic_associations/unary_association) | Employee associated with itself, roles manager and subordinate; optional foreign key to the same table. | `[Recursive FK]` |
| [1_basic_associations/unary_many_to_many](examples/1_basic_associations/unary_many_to_many) | Person with itself, `*` at both ends (follower, followed); junction table `PERSON_PERSON`. | `[Recursive FK]`, `[Table Added]` |
| [1_basic_associations/finite_multiplicity](examples/1_basic_associations/finite_multiplicity) | Project `1` and Task `2..5`; mapped as 1:N, the bounds are not enforced by the database. | `[Bounds Not Enforced]` |
| [2_inheritance/simple](examples/2_inheritance/simple) | Vehicle and its subclass Car; Car uses the key of Vehicle as primary and foreign key. | `[Clean Audit]` |
| [2_inheritance/multilevel](examples/2_inheritance/multilevel) | Chain of three levels: Animal, Mammal, Dog. | `[Clean Audit]` |
| [2_inheritance/multiple](examples/2_inheritance/multiple) | WorkingStudent inherits from Worker and Student, which are unrelated; primary key from Student, second foreign key to Worker. | `[Clean Audit]` |
| [2_inheritance/diamond](examples/2_inheritance/diamond) | Person is the superclass of Employee and Customer; ExternalConsultant inherits from both (two foreign keys on `ID`). | `[Clean Audit]` |
| [3_composition/weak_entity](examples/3_composition/weak_entity) | Building composes Floor, which composes Room; `on delete cascade`, key with an injected sequence number. | `[Weak Entity]` (2) |
| [3_composition/composite_identity](examples/3_composition/composite_identity) | Company composes Department (own key `abbreviation`), which composes Sector. | `[Composite Identity]`, `[Weak Entity]` |
| [3_composition/optional_whole](examples/3_composition/optional_whole) | Building composes Room with the whole as `0..1`; Room keeps its own key and the foreign key is optional. | `[Optional Whole]`, `[PK Added]` |
| [4_association_classes/association_class_NM](examples/4_association_classes/association_class_NM) | Doctor and Patient `*..*` with association class Appointment, which becomes the junction table. | `[Clean Audit]` |
| [4_association_classes/association_class_1N](examples/4_association_classes/association_class_1N) | Doctor and Patient 1:N with association class Appointment; no table, its attribute moves to Patient. | `[Fields Merged]` |
| [4_association_classes/bouml_association_class](examples/4_association_classes/bouml_association_class) | BOUML model: Student and Course N:M, Course and Degree 1:N, association class AcademicYear. | `[BOUML Merge]`, `[Table Added]`, `[Fields Merged]`, `[PK Added]` (3) |
| [5_composite_keys/composite_key](examples/5_composite_keys/composite_key) | StudentGroup has a composite primary key (`pk_year`, `pk_abbreviation`) and is linked to Student by N:M. | `[Table Added]` |
| [6_errors/missing_multiplicity](examples/6_errors/missing_multiplicity) | Minimal 1:N example with one multiplicity removed. | Rejected: no multiplicity defined |
| [6_errors/pk_without_type](examples/6_errors/pk_without_type) | 1:1 example with the type of `pk_id_card` removed. | Rejected: primary key without data type |
| [6_errors/invalid_multiplicity](examples/6_errors/invalid_multiplicity) | Minimal 1:N example with a multiplicity changed to `x`. | Rejected: invalid multiplicity |
| [6_errors/bouml_missing_multiplicity](examples/6_errors/bouml_missing_multiplicity) | BOUML example with one multiplicity removed. | Rejected: no multiplicity defined |

## Errors and warnings

An **error** rejects the model with a message and a hint. A **warning** does not block generation and is listed in the audit report. The catalogue has 62 messages (33 errors, 29 warnings), in class `Msg` of `validator.py`.

## Architecture

Flow: `app.py` (`POST /convert`) → `parser_factory.py` → `parser_signavio.py` / `parser_bouml.py` → `validator.py` → `rules_engine.py` → `sql_generator.py` (SQL and audit report), with `dialects.py` holding the ANSI and MySQL/MariaDB differences. The web interface is in `templates/` and `static/`.

## Running locally

Tested with Python 3.11, 3.12 and 3.13.

```
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000/. `app.py` runs with `debug=True`: for local use only.

## Author and supervision

Daniel Freire. Supervisors: Doutor António Rui Trigo Ribeiro and Doutor Bráulio Alexandre Barreira Alturas. MSc in Information Systems Management (MGSI), Iscte-IUL, 2026.

## Licence

[to be defined]
