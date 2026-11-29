# Quake Radar

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![MongoDB 8](https://img.shields.io/badge/MongoDB-8-47A248)
![License](https://img.shields.io/badge/license-MIT-blue)

Mapa de terremotos recentes. A aplicação lê o feed público do USGS a cada minuto, salva os eventos no MongoDB e mostra tudo em um mapa.

**Site:** https://quake-radar.onrender.com

O site roda no plano gratuito do Render e pode levar até um minuto para abrir se ficou um tempo sem acessos.

Os dados vêm do [USGS Earthquake Hazards Program](https://earthquake.usgs.gov/earthquakes/feed/) e não exigem chave de API.

## O que dá para fazer

- Buscar terremotos em um raio ao redor de um ponto, por exemplo 500 km de Tóquio nos últimos 7 dias.
- Ver os eventos no mapa, com cor e tamanho de acordo com a magnitude.
- Consultar estatísticas por dia, faixa de magnitude e região.
- Receber um aviso no navegador quando entra um evento acima da magnitude escolhida.
- Enviar alertas para o Discord ou o Slack por webhook.
- Comparar a busca com e sem índice geoespacial usando `explain()`.

Eventos com mais de 30 dias são apagados.

## Como rodar

Com Docker:

```bash
docker compose up --build
```

Depois abra http://localhost:5000. Na primeira vez a aplicação baixa o último mês de dados (cerca de 10 mil eventos), então o mapa demora alguns segundos para aparecer preenchido. Nas próximas vezes ela baixa só o período em que ficou parada.

Para configurar o alerta ou o webhook, copie `.env.example` para `.env` e edite:

```bash
cp .env.example .env
```

### Sem Docker para a aplicação

Requer Python 3.12 ou mais recente.

```bash
docker compose up -d mongo
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn quakeradar.main:app --app-dir src --port 5000
```

No PowerShell, o ambiente é ativado com `.venv\Scripts\Activate.ps1`.

### Com um MongoDB já instalado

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

### Testes

```bash
ruff check src tests
pytest
```

Os testes com MongoDB só rodam quando `MONGO_TEST_URI` aponta para um MongoDB em replica set. Cada teste cria e apaga um banco próprio. No CI eles rodam sempre.

```bash
MONGO_TEST_URI="mongodb://localhost:27017/?directConnection=true" pytest
```

## Publicação

### Render e MongoDB Atlas

1. Crie um cluster gratuito no [Atlas](https://www.mongodb.com/atlas) e um usuário com senha forte.
2. Em *Network Access*, libere o acesso da hospedagem. Como o IP de saída pode mudar, o mais simples é `0.0.0.0/0`. Nesse caso a senha é a única proteção.
3. No [Render](https://render.com), crie um *Web Service* a partir do repositório, escolha **Docker** e informe `/health` em *Health Check Path*.
4. Crie a variável `MONGO__CONNECTION_STRING` com o endereço `mongodb+srv://...` do Atlas, sem `directConnection`.

No plano gratuito, o serviço [para depois de 15 minutos sem acessos](https://render.com/docs/faq) e a coleta para junto. Um monitor externo que chame `/health` a cada 10 minutos evita a pausa.

### Servidor próprio

Em um Linux com Docker, rode `docker compose up -d --build` e libere a porta 5000 no firewall. Os contêineres voltam sozinhos quando a máquina reinicia. A Oracle oferece VMs [Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), mas pode recolher as que ficam ociosas.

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

## Como funciona

```mermaid
flowchart LR
    USGS[(Feed do USGS)] -->|a cada 60 s| Collector[UsgsCollector]
    Collector -->|upsert em lote| Mongo[(MongoDB)]
    Mongo -->|change stream| Watcher[AlertWatcher]
    Watcher --> Dispatcher[AlertDispatcher]
    Dispatcher -->|SSE| Browser[Navegador]
    Dispatcher --> Alerts[Banco, log e webhook]
    Browser -->|HTTP| Api[API FastAPI]
    Api --> Mongo
```

Só eventos novos disparam alertas. Quando o USGS corrige um evento que já existe, o documento é substituído e o change stream ignora essa operação, então o mesmo terremoto não avisa duas vezes.

### Pastas

```
src/quakeradar/
├── domain/          Quake e Alert
├── feed/            download e leitura do GeoJSON
├── persistence/     consultas, estatísticas e índices
├── realtime/        distribuição dos eventos para os navegadores
├── alerts/          filtro e envio de alertas
├── workers/         coleta e escuta do change stream
├── api/             rotas e formatos de resposta
├── static/          página do mapa
├── config.py        configurações
├── composition.py   montagem das dependências
└── main.py          aplicação FastAPI
```

## MongoDB

Um documento da coleção `quakes`:

```json
{
  "_id": "us7000abcd",
  "mag": 5.1,
  "place": "45 km SE of Hitachi, Japan",
  "time": "2026-11-01T03:12:45Z",
  "depth_km": 38.2,
  "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000abcd",
  "location": { "type": "Point", "coordinates": [140.9, 36.3] }
}
```

O `_id` é o identificador do USGS, o que impede duplicatas quando a coleta se repete. No GeoJSON a longitude vem antes da latitude.

A coleção `alerts` guarda `quake_id`, `mag`, `place`, `quake_time` e `created_at`.

Recursos usados:

| Recurso | Uso |
|---|---|
| Índice `2dsphere` | Busca por raio com `$nearSphere` e `$geoWithin` |
| Índice TTL em `time` | Remoção dos eventos antigos e filtro por período |
| `bulk_write` com upsert | Gravação da coleta e das correções do USGS |
| Aggregation pipeline | Estatísticas por dia, magnitude e região |
| Change stream | Aviso de eventos novos sem consultar o banco em intervalos |
| `explain()` | Contagem de documentos examinados com e sem índice |

A região das estatísticas é o texto depois da última vírgula de `place`. Em `"45 km SE of Hitachi, Japan"`, a região é `Japan`.

No Docker, o MongoDB roda como replica set de um nó, iniciado pelo healthcheck do `docker-compose.yml`.

## API

| Rota | Parâmetros | Resposta |
|---|---|---|
| `GET /` | | Página do mapa |
| `GET /quakes/near` | `lat`, `lon`, `km` (500), `days` (7), `minMag` | Até 500 terremotos, do mais próximo ao mais distante |
| `GET /stats/per-day` | `days` (30) | Total, média e maior magnitude por dia |
| `GET /stats/by-magnitude` | `days` (30) | Total por faixa de magnitude |
| `GET /stats/by-region` | `days` (30) | As 15 regiões com mais eventos |
| `GET /stats/explain` | `lat`, `lon`, `km`, `semIndice` | Plano e documentos examinados |
| `GET /alerts` | | Os 20 alertas mais recentes |
| `GET /events/stream` | `minMag` (0) | Eventos novos via Server-Sent Events. Retorna `503` acima de 200 conexões |
| `GET /health` | | Situação da conexão com o MongoDB |

`lat` vai de -90 a 90, `lon` de -180 a 180, `km` de 1 a 20000 e `days` de 1 a 30. Valores fora disso retornam `400`.

```bash
curl "http://localhost:5000/quakes/near?lat=35.68&lon=139.69&km=500&days=7&minMag=3"
curl "http://localhost:5000/stats/per-day?days=7"
curl "http://localhost:5000/stats/explain?lat=35.68&lon=139.69&km=500&semIndice=true"
curl -N "http://localhost:5000/events/stream?minMag=2.5"
```

Exemplo de `explain` em uma base com cerca de 9.500 eventos:

| | Com índice | Sem índice |
|---|---|---|
| Plano | `IXSCAN` | `COLLSCAN` |
| Eventos retornados | 25 | 25 |
| Documentos examinados | 35 | 9491 |

## Limitações

- As conexões dos navegadores ficam na memória, então o projeto foi feito para rodar em uma instância só. Com duas, cada alerta seria enviado em dobro.
- A API não tem autenticação nem limite de requisições. Só as conexões ao vivo são limitadas, a 200 por instância; acima disso `/events/stream` retorna `503`.
- O feed do USGS tem alguns minutos de atraso. Não use para decisões de segurança.

## Problemas comuns

**A busca em Recife não retorna nada.** Há pouca atividade sísmica no Brasil. Teste com Tóquio, Santiago, São Francisco ou Jacarta.

**O log mostra "Alertas desativados".** O MongoDB não está em replica set. Veja [Com um MongoDB já instalado](#com-um-mongodb-já-instalado).

**A aplicação não conecta fora do Docker.** Confira se a conexão tem `directConnection=true` e se o contêiner está ativo (`docker compose ps`).

**O alerta no navegador não aparece.** Terremotos fortes são raros. Para testar, reduza a magnitude do aviso para 1 ou 2.

## Licença

MIT. Veja [LICENSE](LICENSE).
