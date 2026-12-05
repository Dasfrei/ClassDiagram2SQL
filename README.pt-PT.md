# ClassDiagram2SQL

**Summary.** ClassDiagram2SQL is a web tool that reads a UML class diagram exported from SAP Signavio (XML) or BOUML (XMI 2.x) and generates the corresponding SQL DDL script for MySQL/MariaDB or ANSI SQL. It validates the model, applies relational mapping rules (keys, N:M junction tables, inheritance, composition, association classes) and produces an audit report listing every automatic decision. It was developed as a master's dissertation project at Iscte - Instituto Universitário de Lisboa.

Ferramenta web, em Python/Flask, que converte diagramas de classes UML (SAP Signavio ou BOUML) em código SQL DDL, com validação do modelo e relatório de auditoria das decisões tomadas.

[English version](README.md)

## Ligações

- Aplicação: https://classdiagram2sql.iscte-iul.pt
- Dissertação: [ligação para o repositório do Iscte — a preencher]

**Como citar:** Freire, D. (2026). *ClassDiagram2SQL — Geração de Código SQL DDL a partir de Diagramas de Classes UML* [Dissertação de mestrado, Iscte – Instituto Universitário de Lisboa].

## O que faz

- **Entrada:** SAP Signavio (`.xml`) ou BOUML (`.xmi`, XMI 2.x, UML 2.1).
- **Dialetos de saída:** MySQL/MariaDB ou ANSI SQL.
- **Separadores de resultado:** Schema Preview, SQL Code e relatório de auditoria. Exportação: Copy SQL, Download .sql e Download Zip (SQL + auditoria). `[Inferência]` O conteúdo do ZIP lê-se em `static/js/main.js` na versão de 3 de julho de 2026, não verificada no HEAD.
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

Cada pasta de [`examples/`](examples/) tem o modelo (`model.xml` ou `model.xmi`), o `output.sql` e o `audit_report.txt` gerados (ou `error.txt`, se o modelo for recusado) e um README curto. O `minimal_1N` tem também `output_ansi.sql`.

| Categoria | Exemplos |
|---|---|
| Associações básicas | [minimal_1N](examples/1_basic_associations/minimal_1N), [one_to_one](examples/1_basic_associations/one_to_one), [many_to_many](examples/1_basic_associations/many_to_many), [unary_association](examples/1_basic_associations/unary_association), [unary_many_to_many](examples/1_basic_associations/unary_many_to_many), [finite_multiplicity](examples/1_basic_associations/finite_multiplicity) |
| Herança | [simple](examples/2_inheritance/simple), [multilevel](examples/2_inheritance/multilevel), [multiple](examples/2_inheritance/multiple), [diamond](examples/2_inheritance/diamond) |
| Composição | [weak_entity](examples/3_composition/weak_entity), [composite_identity](examples/3_composition/composite_identity), [optional_whole](examples/3_composition/optional_whole) |
| Classes de associação | [association_class_NM](examples/4_association_classes/association_class_NM), [association_class_1N](examples/4_association_classes/association_class_1N), [bouml_association_class](examples/4_association_classes/bouml_association_class) |
| Chaves compostas | [composite_key](examples/5_composite_keys/composite_key) |
| Erros (modelo recusado) | [missing_multiplicity](examples/6_errors/missing_multiplicity), [pk_without_type](examples/6_errors/pk_without_type), [invalid_multiplicity](examples/6_errors/invalid_multiplicity), [bouml_missing_multiplicity](examples/6_errors/bouml_missing_multiplicity) |

`python scripts/run_examples.py` regenera os resultados e compara-os com os ficheiros guardados (`--write` sobrescreve-os). Os 17 `output.sql` executaram em MariaDB 10.11 sem erros; o `output_ansi.sql` não foi executado, porque o MariaDB 10.11 rejeita `generated always as identity`.

## Erros e avisos

Um **erro** recusa o modelo, com mensagem e indicação de correção. Um **aviso** não impede a geração e fica no relatório de auditoria. O catálogo tem 62 mensagens (33 erros, 29 avisos), na classe `Msg` de `validator.py`.

## Arquitetura

Fluxo: `app.py` (`POST /convert`) → `parser_factory.py` → `parser_signavio.py` / `parser_bouml.py` → `validator.py` → `rules_engine.py` → `sql_generator.py` (SQL e relatório), com `dialects.py` a guardar as diferenças entre ANSI e MySQL/MariaDB. A interface web está em `templates/` e `static/`.

## Executar localmente

Testado com Python 3.13 (`[Inferência]` versão mínima não determinada).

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
