# Skate Shop Completa (HTML + Backend + Banco de Dados)

Este projeto entrega uma loja virtual funcional para skate shop com:

- Cadastro e login de usuários
- Catálogo de produtos
- Carrinho de compras
- Finalização de pedido
- Histórico de pedidos por conta
- Banco de dados SQLite (arquivo local)

## Rodar com Python (se você tiver Python)

```bash
python3 app.py
```

Acesse: `http://localhost:8000`

## Rodar sem Python (recomendado para quem não tem Python)

Você pode rodar com Docker:

```bash
docker compose up --build
```

Acesse: `http://localhost:8000`

### Parar

```bash
docker compose down
```

### Dados persistentes

O banco fica em um volume Docker (`skateshop_data`), então os dados continuam mesmo após reiniciar o container.

## Banco de dados

- Arquivo padrão local: `skateshop.db`
- Pode customizar com variável: `SKATESHOP_DB=/caminho/db.sqlite3`

## Deploy

Você pode hospedar em qualquer VPS/plataforma que execute Python 3 **ou** Docker.
Para banco hospedado (PostgreSQL/MySQL), o próximo passo é migrar da camada SQLite para um driver SQL dessas bases.
