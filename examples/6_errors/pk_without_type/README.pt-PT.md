# Erro: chave primária sem tipo

Derivado do exemplo 1:1: foi apagado o tipo do atributo `pk_id_card` de Person.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Resultado esperado: modelo recusado; ver `error.txt`.
- Motivo: o tipo de uma chave primária é herdado por todas as chaves estrangeiras que a referenciam.

## Ficheiros

- `error.txt`
- `model.xml`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
