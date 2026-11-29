# Quake Radar

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![MongoDB 8](https://img.shields.io/badge/MongoDB-8-47A248)

Mapa de terremotos recentes no mundo todo. A cada minuto o site busca os eventos novos no feed público do [USGS](https://earthquake.usgs.gov/earthquakes/feed/), salva no MongoDB e mostra no mapa.

**Acesse:** https://quake-radar.onrender.com

![Tela do Quake Radar com a busca em Tóquio](docs/assets/image.png)

O site roda no plano gratuito do Render. Se ficou um tempo sem acessos, a primeira visita pode levar até um minuto para abrir.

## Como usar

### Buscar terremotos em uma área

1. Escolha uma cidade em **Região** ou clique em qualquer ponto do mapa.
2. Ajuste o **Raio (km)** e os **Dias** que quer ver, até 30.
3. Se quiser só os mais fortes, preencha a **Magnitude mínima**.
4. Clique em **Buscar**.

O círculo tracejado mostra a área da busca. Cada terremoto aparece como um círculo, maior e mais quente conforme a magnitude:

| Cor | Magnitude |
|---|---|
| Azul | menor que 2 |
| Verde | 2 a 4 |
| Amarelo | 4 a 5 |
| Laranja | 5 a 6 |
| Vermelho | 6 ou mais |

Clique em um círculo para ver o local, a hora, a profundidade e o link para a página do evento no USGS.

### Ler o painel

- **Resumo:** quantidade de eventos encontrados, maior magnitude e média.
- **Mais fortes na área:** os 10 maiores da busca. Clique em um para centralizar o mapa nele.
- **Terremotos por dia (mundo):** total de eventos no planeta em cada dia do período escolhido.
- **Alertas gravados:** os eventos acima de magnitude 5 registrados pelo servidor.

A página se atualiza sozinha a cada minuto.

### Receber avisos ao vivo

Em **Avisar a partir da magnitude**, escolha um valor. Com a página aberta, cada terremoto novo acima dele aparece em um aviso no canto da tela, na lista do painel e no mapa.

Terremotos fortes são raros. Para ver o aviso funcionando, use um valor baixo, como 2, e espere alguns minutos.

### Dicas

- O Brasil tem pouca atividade sísmica, então buscas em Recife quase sempre voltam vazias. Tóquio, Santiago, São Francisco e Jacarta têm eventos quase todos os dias.
- A busca mostra no máximo 500 eventos, sempre os mais próximos do centro.
- Os dados do USGS chegam com alguns minutos de atraso. Use o site para estudo, não para decisões de segurança.

## Rodar no seu computador

Com Docker:

```bash
docker compose up --build
```

Depois abra http://localhost:5000. Para rodar sem Docker, configurar o MongoDB ou o webhook do Discord e Slack, veja [Desenvolvimento](docs/desenvolvimento.md).

## Documentação

| Documento | Conteúdo |
|---|---|
| [Arquitetura](docs/arquitetura.md) | Componentes, fluxo dos dados, pastas e uso do MongoDB |
| [API](docs/api.md) | Rotas, parâmetros e exemplos |
| [Desenvolvimento](docs/desenvolvimento.md) | Execução local, configuração, testes e problemas comuns |
| [Publicação](docs/publicacao.md) | Deploy no Render com MongoDB Atlas ou em servidor próprio |

## Licença

MIT. Veja [LICENSE](LICENSE).
