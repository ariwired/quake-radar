# API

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

A documentação interativa do FastAPI fica em `/docs`.

## Exemplos

Os exemplos usam o endereço local. Para o site publicado, troque por `https://quake-radar.onrender.com`.

```bash
curl "http://localhost:5000/quakes/near?lat=35.68&lon=139.69&km=500&days=7&minMag=3"
```

```json
[
  {
    "id": "us7000abcd",
    "mag": 5.1,
    "place": "45 km SE of Hitachi, Japan",
    "time": "2026-11-01T03:12:45Z",
    "depthKm": 38.2,
    "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000abcd",
    "lat": 36.3,
    "lon": 140.9
  }
]
```

```bash
curl "http://localhost:5000/stats/per-day?days=7"
curl "http://localhost:5000/stats/by-magnitude"
curl "http://localhost:5000/stats/by-region"
```

Com e sem o índice geoespacial:

```bash
curl "http://localhost:5000/stats/explain?lat=35.68&lon=139.69&km=500"
curl "http://localhost:5000/stats/explain?lat=35.68&lon=139.69&km=500&semIndice=true"
```

```json
{ "plan": "IXSCAN", "returned": 25, "documentsExamined": 35, "keysExamined": 44, "totalDocuments": 9491 }
```

Eventos ao vivo de magnitude 2,5 ou mais:

```bash
curl -N "http://localhost:5000/events/stream?minMag=2.5"
```
