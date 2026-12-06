# ClassDiagram2SQL

**Summary.** ClassDiagram2SQL is a web tool that reads a UML class diagram exported from SAP Signavio (XML) or BOUML (XMI 2.x) and generates the corresponding SQL DDL script for MySQL/MariaDB or ANSI SQL. It validates the model, applies relational mapping rules (keys, N:M junction tables, inheritance, composition, association classes) and produces an audit report listing every automatic decision. It was developed as a master's dissertation project at Iscte - Instituto Universitário de Lisboa.

Ferramenta web, em Python/Flask, que converte diagramas de classes UML (SAP Signavio ou BOUML) em código SQL DDL, com validação do modelo e relatório de auditoria das decisões tomadas.

[English version](README.md)

## Ligações

- Aplicação: https://classdiagram2sql.vercel.app/

**Como citar:** Freire, D. (2026). *ClassDiagram2SQL — Geração de Código SQL DDL a partir de Diagramas de Classes UML* [Dissertação de mestrado, Iscte – Instituto Universitário de Lisboa].

## O que faz

- **Entrada:** SAP Signavio (`.xml`) ou BOUML (`.xmi`, XMI 2.x, UML 2.1).
- **Dialetos de saída:** MySQL/MariaDB ou ANSI SQL.
- **Separadores de resultado:** Schema Preview, SQL Code e relatório de auditoria. Exportação: Copy SQL, Download .sql e Download Zip (SQL + auditoria).
- **Limite:** 2 MB por ficheiro (HTTP 413 acima disso).
- **Sem persistência:** o ficheiro carregado é guardado temporariamente e apagado após o processamento; não há base de dados.

## Preparar o diagrama

Fonte: o «Quick Guide & Best Practices» de `templates/index.html`.

**Exportar do SAP Signavio:** abrir a pasta do diagrama, selecionar o diagrama de classes (só são suportadas classes complexas), Import/Export, Export XML.

**Exportar do BOUML:** apagar também na árvore (*tree view*) os elementos removidos, depois Tools, Generate XMI 2.x, e escolher UML 2.1.

**Regras de modelação**

- **Chaves primárias:** prefixo `pk_` no atributo (ex.: `pk_nif`). Caso contrário o motor pode injetar um ID artificial. O código aceita também a marcação nativa (estereótipo «primary key» no BOUML, propriedade `primary key` no Signavio); misturar as duas convenções no mesmo modelo é erro.
- **Multiplicidades** obrigatórias nos dois extremos (`1`, `*`, `0..1`); determinam onde fica a chave estrangeira.
- **Nomes de papel:** distintos quando há várias linhas entre as mesmas duas classes, ou uma associação a si própria.
- **Tipos de dados:** tipos SQL standard. Sem comprimento, usa-se `varchar(255)` e `decimal(10,2)`; um tipo desconhecido passa a `VARCHAR(255)`.
- **1:N, 1:1, N:M:** associações simples. `*` nos dois extremos gera tabela de junção.
- **Herança:** usar Generalização; as subclasses herdam a chave primária da superclasse.
- **Classes de associação:** no Signavio, ligar a classe à linha da associação com uma *Annotation Edge*; no BOUML, usar o `AssociationClass` nativo.
- **Eliminação:** Composição (losango preenchido) gera `ON DELETE CASCADE`; associações simples geram `RESTRICT`.
- **Evitar:** associações dirigidas, dependências, realizações e interfaces.

## Exemplos

Cada pasta de [`examples/`](examples/) tem um ficheiro de modelo: `model.xml` (SAP Signavio) ou `model.xmi` (BOUML). Basta carregá-lo na aplicação, com a ferramenta correspondente, para ver o resultado. A última coluna indica os avisos que o relatório de auditoria mostra, ou o erro quando o modelo é recusado.

| Exemplo | O que mostra | Resultado esperado |
|---|---|---|
| [1_basic_associations/minimal_1N](examples/1_basic_associations/minimal_1N) | Customer, Employee e Contract; Contract tem `*` face a ambos, por isso as chaves estrangeiras ficam em Contract. | `[PK Added]` |
| [1_basic_associations/one_to_one](examples/1_basic_associations/one_to_one) | Person e Passport, 1:1; a chave estrangeira em Passport é `unique`. | `[PK Added]` |
| [1_basic_associations/many_to_many](examples/1_basic_associations/many_to_many) | Student e Course com `*` nos dois extremos; tabela de junção `STUDENT_COURSE`. | `[Table Added]` |
| [1_basic_associations/unary_association](examples/1_basic_associations/unary_association) | Employee associado a si próprio, papéis manager e subordinate; chave estrangeira opcional para a mesma tabela. | `[Recursive FK]` |
| [1_basic_associations/unary_many_to_many](examples/1_basic_associations/unary_many_to_many) | Person com ela própria, `*` nos dois extremos (follower, followed); tabela de junção `PERSON_PERSON`. | `[Recursive FK]`, `[Table Added]` |
| [1_basic_associations/finite_multiplicity](examples/1_basic_associations/finite_multiplicity) | Project `1` e Task `2..5`; mapeado como 1:N, os limites não são impostos pela base de dados. | `[Bounds Not Enforced]` |
| [2_inheritance/simple](examples/2_inheritance/simple) | Vehicle e a subclasse Car; Car usa a chave de Vehicle como chave primária e estrangeira. | `[Clean Audit]` |
| [2_inheritance/multilevel](examples/2_inheritance/multilevel) | Cadeia de três níveis: Animal, Mammal, Dog. | `[Clean Audit]` |
| [2_inheritance/multiple](examples/2_inheritance/multiple) | WorkingStudent herda de Worker e Student, sem relação entre si; chave primária de Student, segunda chave estrangeira para Worker. | `[Clean Audit]` |
| [2_inheritance/diamond](examples/2_inheritance/diamond) | Person é a superclasse de Employee e Customer; ExternalConsultant herda de ambas (duas chaves estrangeiras em `ID`). | `[Clean Audit]` |
| [3_composition/weak_entity](examples/3_composition/weak_entity) | Building compõe Floor, que compõe Room; `on delete cascade`, chave com número de sequência injetado. | `[Weak Entity]` (2) |
| [3_composition/composite_identity](examples/3_composition/composite_identity) | Company compõe Department (chave própria `abbreviation`), que compõe Sector. | `[Composite Identity]`, `[Weak Entity]` |
| [3_composition/optional_whole](examples/3_composition/optional_whole) | Building compõe Room com o todo `0..1`; Room mantém a chave própria e a chave estrangeira é opcional. | `[Optional Whole]`, `[PK Added]` |
| [4_association_classes/association_class_NM](examples/4_association_classes/association_class_NM) | Doctor e Patient `*..*` com a classe de associação Appointment, que passa a tabela de junção. | `[Clean Audit]` |
| [4_association_classes/association_class_1N](examples/4_association_classes/association_class_1N) | Doctor e Patient 1:N com a classe de associação Appointment; sem tabela, o atributo passa para Patient. | `[Fields Merged]` |
| [4_association_classes/bouml_association_class](examples/4_association_classes/bouml_association_class) | Modelo BOUML: Student e Course N:M, Course e Degree 1:N, classe de associação AcademicYear. | `[BOUML Merge]`, `[Table Added]`, `[Fields Merged]`, `[PK Added]` (3) |
| [5_composite_keys/composite_key](examples/5_composite_keys/composite_key) | StudentGroup tem chave primária composta (`pk_year`, `pk_abbreviation`) e liga-se a Student por N:M. | `[Table Added]` |
| [6_errors/missing_multiplicity](examples/6_errors/missing_multiplicity) | Exemplo mínimo 1:N com uma multiplicidade removida. | Rejeitado: sem multiplicidade |
| [6_errors/pk_without_type](examples/6_errors/pk_without_type) | Exemplo 1:1 com o tipo de `pk_id_card` removido. | Rejeitado: chave primária sem tipo |
| [6_errors/invalid_multiplicity](examples/6_errors/invalid_multiplicity) | Exemplo mínimo 1:N com uma multiplicidade alterada para `x`. | Rejeitado: multiplicidade inválida |
| [6_errors/bouml_missing_multiplicity](examples/6_errors/bouml_missing_multiplicity) | Exemplo BOUML com uma multiplicidade removida. | Rejeitado: sem multiplicidade |

## Erros e avisos

Um **erro** recusa o modelo, com mensagem e indicação de correção. Um **aviso** não impede a geração e fica no relatório de auditoria. O catálogo tem 62 mensagens (33 erros, 29 avisos), na classe `Msg` de `validator.py`.

## Arquitetura

Fluxo: `app.py` (`POST /convert`) → `parser_factory.py` → `parser_signavio.py` / `parser_bouml.py` → `validator.py` → `rules_engine.py` → `sql_generator.py` (SQL e relatório), com `dialects.py` a guardar as diferenças entre ANSI e MySQL/MariaDB. A interface web está em `templates/` e `static/`.

## Executar localmente

Testado com Python 3.11, 3.12 e 3.13.

```
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abrir http://127.0.0.1:5000/. O `app.py` corre com `debug=True`: só para uso local.

## Autor e orientação

Daniel Freire. Orientadores: Doutor António Rui Trigo Ribeiro e Doutor Bráulio Alexandre Barreira Alturas. Mestrado em Gestão de Sistemas de Informação (MGSI), Iscte-IUL, 2026.

## Licença

[a definir]
