# Erro: multiplicidade em falta

Derivado do exemplo mínimo 1:N: foi apagada a multiplicidade `*` de um dos extremos de uma associação.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- Resultado esperado: o modelo é recusado (HTTP 400). Não há SQL nem relatório de auditoria; a mensagem está em `error.txt`.
- Motivo: as multiplicidades são obrigatórias nos dois extremos, porque determinam onde fica a chave estrangeira.

## Ficheiros

- `error.txt`
- `model.xml`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
