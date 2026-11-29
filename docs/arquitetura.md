# Arquitetura

## Visão geral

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

1. O `UsgsCollector` baixa o feed GeoJSON do USGS e grava os eventos no MongoDB.
2. O `AlertWatcher` escuta, por change stream, cada evento inserido.
3. O `AlertDispatcher` ignora eventos com mais de 6 horas, envia os recentes aos navegadores conectados e, acima da magnitude mínima, grava o alerta, registra no log e chama o webhook.
4. A API FastAPI atende a página e as consultas.

Só eventos novos disparam alertas. Quando o USGS corrige um evento que já existe, o documento é substituído e o change stream ignora essa operação, então o mesmo terremoto não avisa duas vezes.

### Coleta ao iniciar

Ao iniciar, o coletor baixa o menor feed que cobre o período em que a aplicação ficou parada:

| Último evento salvo | Feed |
|---|---|
| Menos de ~48 minutos | `all_hour` |
| Menos de ~19 horas | `all_day` |
| Menos de ~5,6 dias | `all_week` |
| Mais antigo, ou banco vazio | `all_month` |

Depois disso, consulta `all_hour` a cada minuto. Se a carga inicial falhar, ela é repetida no ciclo seguinte.

## Pastas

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

As camadas conversam por interfaces (`Protocol`), e as implementações concretas são montadas em `composition.py`.

## Componentes

| Componente | Responsabilidade |
|---|---|
| `UsgsCollector` | Escolhe o feed inicial e consulta o feed ao vivo a cada ciclo |
| `UsgsFeedClient` | Baixa o feed com `httpx` |
| `UsgsParser` | Converte o GeoJSON em `Quake` e descarta eventos inválidos |
| `MongoQuakeRepository` | Upsert em lote, busca por raio, último evento e change stream |
| `MongoQuakeStatsRepository` | Agregações e `explain()` |
| `MongoAlertRepository` | Grava e lista alertas |
| `QuakeIndexInitializer` | Cria os índices ao iniciar |
| `AlertWatcher` | Escuta o change stream e reabre com espera crescente se ele cair |
| `AlertDispatcher` | Filtra por idade e magnitude e aciona os notificadores |
| `QuakeBroadcaster` | Fila em memória por navegador, com limite de 200 conexões |
| `AlertNotifier` | Gravação no banco, log e webhook |

## MongoDB

### Documentos

Coleção `quakes`:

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

### Recursos usados

| Recurso | Uso |
|---|---|
| Índice `2dsphere` | Busca por raio com `$nearSphere` e `$geoWithin` |
| Índice TTL em `time` | Remoção dos eventos com mais de 30 dias e filtro por período |
| `bulk_write` com upsert | Gravação da coleta e das correções do USGS |
| Aggregation pipeline | Estatísticas por dia, magnitude e região |
| Change stream | Aviso de eventos novos sem consultar o banco em intervalos |
| `explain()` | Contagem de documentos examinados com e sem índice |

### Agregações

Por dia, com total, média e maior magnitude:

```json
[
  { "$match": { "mag": { "$ne": null }, "time": { "$gte": "<agora - N dias>" } } },
  { "$group": {
      "_id": { "$dateToString": { "format": "%Y-%m-%d", "date": "$time" } },
      "total": { "$sum": 1 }, "avg": { "$avg": "$mag" }, "max": { "$max": "$mag" } } },
  { "$sort": { "_id": 1 } }
]
```

Por faixa de magnitude, com `$bucket` nas fronteiras `[-10, 2, 4, 5, 6, 10]`.

Por região, usando o texto depois da última vírgula de `place`. Em `"45 km SE of Hitachi, Japan"`, a região é `Japan`:

```json
[
  { "$addFields": { "region": { "$trim": { "input":
      { "$arrayElemAt": [ { "$split": ["$place", ","] }, -1 ] } } } } },
  { "$group": { "_id": "$region", "total": { "$sum": 1 }, "max": { "$max": "$mag" } } },
  { "$sort": { "total": -1 } },
  { "$limit": 15 }
]
```

### Ganho do índice

`explain` da mesma busca em uma base com cerca de 9.500 eventos:

| | Com índice | Sem índice |
|---|---|---|
| Plano | `IXSCAN` | `COLLSCAN` |
| Eventos retornados | 25 | 25 |
| Documentos examinados | 35 | 9491 |

### Replica set

Change streams só funcionam em replica set. O Atlas já vem assim, e o `docker-compose.yml` sobe o MongoDB como replica set de um nó. Sem replica set, a busca e as estatísticas funcionam, mas os alertas ficam desativados.

## Limitações

- As conexões dos navegadores ficam na memória, então o projeto foi feito para rodar em uma instância só. Com duas, cada alerta seria enviado em dobro.
- A API não tem autenticação nem limite de requisições. Só as conexões ao vivo são limitadas, a 200 por instância.
