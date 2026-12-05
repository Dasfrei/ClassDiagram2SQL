# ClassDiagram2SQL

**Summary.** ClassDiagram2SQL is a web tool that reads a UML class diagram exported from SAP Signavio (XML) or BOUML (XMI 2.x) and generates the corresponding SQL DDL script for MySQL/MariaDB or ANSI SQL. It validates the model, applies relational mapping rules (keys, N:M junction tables, inheritance, composition, association classes) and produces an audit report listing every automatic decision. It was developed as a master's dissertation project at Iscte - Instituto Universitário de Lisboa.

[Versão em português](README.pt-PT.md)

## Links

- Application: https://classdiagram2sql.iscte-iul.pt
- Dissertation: [Iscte repository link — to be filled in]

**How to cite:** Freire, D. (2026). *ClassDiagram2SQL — Geração de Código SQL DDL a partir de Diagramas de Classes UML* [Master's dissertation, Iscte – Instituto Universitário de Lisboa].

## What it does

- **Input:** SAP Signavio (`.xml`) or BOUML (`.xmi`, XMI 2.x, UML 2.1).
- **Output dialects:** MySQL/MariaDB or ANSI SQL.
- **Result tabs:** Schema Preview, SQL Code and audit report. Exports: Copy SQL, Download .sql and Download Zip (SQL + audit). `[Inference]` The ZIP contents come from `static/js/main.js` as of the 3 July 2026 version, not checked on HEAD.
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

Each folder in [`examples/`](examples/) has the model (`model.xml` or `model.xmi`), the generated `output.sql` and `audit_report.txt` (or `error.txt` if the model is rejected), and a short README. `minimal_1N` also has `output_ansi.sql`.

| Category | Examples |
|---|---|
| Basic associations | [minimal_1N](examples/1_basic_associations/minimal_1N), [one_to_one](examples/1_basic_associations/one_to_one), [many_to_many](examples/1_basic_associations/many_to_many), [unary_association](examples/1_basic_associations/unary_association), [unary_many_to_many](examples/1_basic_associations/unary_many_to_many), [finite_multiplicity](examples/1_basic_associations/finite_multiplicity) |
| Inheritance | [simple](examples/2_inheritance/simple), [multilevel](examples/2_inheritance/multilevel), [multiple](examples/2_inheritance/multiple), [diamond](examples/2_inheritance/diamond) |
| Composition | [weak_entity](examples/3_composition/weak_entity), [composite_identity](examples/3_composition/composite_identity), [optional_whole](examples/3_composition/optional_whole) |
| Association classes | [association_class_NM](examples/4_association_classes/association_class_NM), [association_class_1N](examples/4_association_classes/association_class_1N), [bouml_association_class](examples/4_association_classes/bouml_association_class) |
| Composite keys | [composite_key](examples/5_composite_keys/composite_key) |
| Errors (model rejected) | [missing_multiplicity](examples/6_errors/missing_multiplicity), [pk_without_type](examples/6_errors/pk_without_type), [invalid_multiplicity](examples/6_errors/invalid_multiplicity), [bouml_missing_multiplicity](examples/6_errors/bouml_missing_multiplicity) |

`python scripts/run_examples.py` regenerates the results and compares them with the saved files (`--write` overwrites them). The 17 `output.sql` files ran on MariaDB 10.11 without errors; `output_ansi.sql` was not run, since MariaDB 10.11 rejects `generated always as identity`.

## Errors and warnings

An **error** rejects the model with a message and a hint. A **warning** does not block generation and is listed in the audit report. The catalogue has 62 messages (33 errors, 29 warnings), in class `Msg` of `validator.py`.

## Architecture

Flow: `app.py` (`POST /convert`) → `parser_factory.py` → `parser_signavio.py` / `parser_bouml.py` → `validator.py` → `rules_engine.py` → `sql_generator.py` (SQL and audit report), with `dialects.py` holding the ANSI and MySQL/MariaDB differences. The web interface is in `templates/` and `static/`.

## Running locally

Tested with Python 3.13 (`[Inference]` minimum version not determined).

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
