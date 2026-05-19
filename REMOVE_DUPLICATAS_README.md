# Script de Remoção de Duplicatas - BOVA11

## Sobre

O script `remove_duplicatas_bova11.py` remove registros duplicados da tabela `bova11` no PostgreSQL, mantendo apenas um registro para cada combinação única de colunas-chave.

## Uso Básico

### Modo de Simulação (Recomendado para começar)
```bash
python remove_duplicatas_bova11.py --dry-run
```
Mostra quantas duplicatas existem SEM deletar nada.

### Remover Duplicatas (Modo Real)
```bash
python remove_duplicatas_bova11.py
```
Será solicitada confirmação antes de deletar.

## Opções de Configuração

### Credenciais do Banco
```bash
python remove_duplicatas_bova11.py \
  --host localhost \
  --port 5432 \
  --dbname black-scholes-db \
  --user postgres \
  --password bc123
```

Defaults:
- `--host`: localhost
- `--port`: 5432
- `--dbname`: black-scholes-db
- `--user`: postgres
- `--password`: bc123

### Tabela e Colunas

```bash
# Especificar tabela diferente
python remove_duplicatas_bova11.py --table bova11_options

# Especificar colunas-chave customizadas
python remove_duplicatas_bova11.py \
  --key-cols ticker,expiration_date,strike

# Default das colunas-chave:
# ticker,option_type,expiration_date,strike
```

### Outros

```bash
# Modo verbose (exibe mais detalhes)
python remove_duplicatas_bova11.py -v

# Modo verbose com dry-run
python remove_duplicatas_bova11.py --dry-run -v
```

## Exemplos Práticos

### Exemplo 1: Checar duplicatas sem fazer nada
```bash
python remove_duplicatas_bova11.py --dry-run
```

**Saída esperada:**
```
======================================================================
Remoção de Duplicatas - Tabela: bova11
======================================================================
Configuração do Banco:
  Host: localhost:5432
  Banco: black-scholes-db
  Usuário: postgres

Colunas Chave: ticker, option_type, expiration_date, strike
Modo: DRY-RUN
======================================================================

Coletando informações da tabela...

Estatísticas da Tabela:
  Total de linhas: 1500
  Colunas: 8

Analisando duplicatas...

Resultado da Análise:
  Grupos com duplicatas: 12
  Linhas a deletar: 45
  Linhas após limpeza: 1455

======================================================================
MODO DRY-RUN: Nenhuma exclusão foi realizada.
======================================================================
```

### Exemplo 2: Remover duplicatas com confirmação
```bash
python remove_duplicatas_bova11.py
```

O script vai perguntar:
```
Deseja deletar 45 linhas duplicadas? (s/n):
```

Digite `s` para confirmar ou `n` para cancelar.

### Exemplo 3: Usar modo verbose para ver os grupos duplicados
```bash
python remove_duplicatas_bova11.py --dry-run -v
```

Mostra os primeiros 10 grupos de duplicatas encontrados.

## Comportamento

1. **Identifica duplicatas**: Agrupa linhas pelas colunas-chave especificadas
2. **Mantém uma linha**: Para cada grupo duplicado, mantém a linha com menor `id`
3. **Remove as demais**: Deleta todas as outras linhas do grupo
4. **Seguro**: Pede confirmação antes de deletar (exceto com `--dry-run`)

## Requisitos

- Python 3.8+
- psycopg2 (incluído em requirements.txt)
- Acesso ao banco PostgreSQL com credenciais corretas
- Arquivo `db_black/scripts/db_conexao.py` deve existir

## Troubleshooting

### Erro: "db_conexao.py não encontrado"
Certifique-se de executar o script a partir do diretório raiz do projeto.

### Erro: "Tabela não encontrada"
Verifique se a tabela existe e o nome está correto com `--table`.

### Erro de conexão ao banco
Verifique:
- Se o PostgreSQL está rodando
- Credenciais corretas (host, port, user, password)
- Nome do banco existe
- Docker está rodando (se usar docker-compose)

### Cancelar operação
Pressione `Ctrl+C` a qualquer momento para cancelar.

## Dica de Segurança

Sempre execute com `--dry-run` primeiro para ver quantas linhas serão deletadas!

```bash
python remove_duplicatas_bova11.py --dry-run
python remove_duplicatas_bova11.py --dry-run -v  # Com detalhes
```

Depois de confirmar, execute sem `--dry-run`:

```bash
python remove_duplicatas_bova11.py
```
