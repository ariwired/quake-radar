# Desenvolvimento

## Com Docker

```bash
docker compose up --build
```

Abra http://localhost:5000. Na primeira vez a aplicação baixa o último mês de dados (cerca de 10 mil eventos), então o mapa demora alguns segundos para aparecer preenchido. Nas próximas vezes ela baixa só o período em que ficou parada.

Para configurar o alerta ou o webhook, copie `.env.example` para `.env` e edite:

```bash
cp .env.example .env
```

## Sem Docker para a aplicação

Requer Python 3.12 ou mais recente.

```bash
docker compose up -d mongo
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn quakeradar.main:app --app-dir src --port 5000
```

No PowerShell, o ambiente é ativado com `.venv\Scripts\Activate.ps1`.

Para usar o MongoDB Atlas em vez do Docker, coloque no `.env` a conexão do Atlas (veja [Publicação](publicacao.md)):

```
MONGO__CONNECTION_STRING=mongodb+srv://usuario:senha@cluster.xxxxx.mongodb.net/?appName=quake-radar
```

## Com um MongoDB já instalado

O projeto usa change streams, que só funcionam em replica set. Sem isso, a busca e as estatísticas funcionam, mas os alertas ficam desativados e o log avisa. Para ativar, adicione ao `mongod.cfg`:

```yaml
replication:
  replSetName: rs0
```

Reinicie o serviço como administrador (`Restart-Service MongoDB`) e rode uma vez no `mongosh` ou no shell do Compass:

```js
rs.initiate({ _id: "rs0", members: [{ _id: 0, host: "127.0.0.1:27017" }] })
```

Se preferir o MongoDB do Docker e a porta 27017 estiver ocupada, defina `MONGO_PORT=27018` no `.env` e use a mesma porta na conexão.

## Configuração

As opções estão em `src/quakeradar/config.py` e podem ser alteradas por variáveis de ambiente ou pelo `.env`.

| Variável | Padrão | Descrição |
|---|---|---|
| `MONGO__CONNECTION_STRING` | `mongodb://localhost:27017/?directConnection=true` | Conexão com o MongoDB |
| `MONGO__DATABASE` | `quakeradar` | Nome do banco |
| `MONGO__RETENTION_DAYS` | `30` | Dias até um evento ser apagado |
| `COLLECTOR__BASE_URL` | feeds do USGS | Endereço base dos feeds GeoJSON |
| `COLLECTOR__BACKFILL_FEED` | `all_month` | Feed carregado ao iniciar com o banco vazio ou parado há mais de alguns dias |
| `COLLECTOR__LIVE_FEED` | `all_hour` | Feed consultado a cada ciclo |
| `COLLECTOR__INTERVAL_SECONDS` | `60` | Intervalo entre consultas |
| `ALERT__MIN_MAGNITUDE` | `5.0` | Magnitude mínima para salvar o alerta e enviar o webhook |
| `ALERT__MAX_EVENT_AGE_HOURS` | `6` | Eventos mais antigos não geram alerta |
| `ALERT__WEBHOOK_URL` | vazio | Webhook do Discord ou Slack |

O aviso no navegador usa a magnitude escolhida na própria página. `ALERT__MIN_MAGNITUDE` vale só para o que é salvo e enviado ao webhook.

## Testes

```bash
ruff check src tests
pytest
```

Os testes com MongoDB só rodam quando `MONGO_TEST_URI` aponta para um MongoDB em replica set. Cada teste cria e apaga um banco próprio. No CI eles rodam sempre.

```bash
MONGO_TEST_URI="mongodb://localhost:27017/?directConnection=true" pytest
```

## Problemas comuns

**O log mostra "Alertas desativados".** O MongoDB não está em replica set. Veja [Com um MongoDB já instalado](#com-um-mongodb-já-instalado).

**`bad auth : authentication failed` ao usar o Atlas.** A senha na conexão está errada ou ainda tem o texto `<db_password>`. Troque pelo valor real, sem `<` e `>`.

**A aplicação não conecta fora do Docker.** Confira se a conexão tem `directConnection=true` e se o contêiner está ativo (`docker compose ps`).
