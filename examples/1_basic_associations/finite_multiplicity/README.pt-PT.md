# Multiplicidade finita

Project e Task com multiplicidades `1` e `2..5`.

Ferramenta: SAP Signavio (`model.xml`).

## Resultado

- A relação é mapeada como 1:N, com a chave estrangeira em Task.
- Avisos esperados (1): `[Bounds Not Enforced]`. Os limites numéricos não são impostos pela base de dados; a contagem exata tem de ser validada na aplicação.
- Erros esperados: nenhum.

## Ficheiros

- `audit_report.txt`
- `model.xml`
- `output.sql`

Os ficheiros gerados são produzidos por `python scripts/run_examples.py --write`. A linha `Generated On` varia a cada execução.

English version: [README.md](README.md).
