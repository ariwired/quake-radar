# Publicação

O GitHub Pages não serve para este projeto, porque só hospeda arquivos estáticos. É preciso um lugar que mantenha o Python rodando, além de um MongoDB.

## Render e MongoDB Atlas

É assim que https://quake-radar.onrender.com está publicado.

### Atlas

1. Crie um cluster **Free** no [Atlas](https://www.mongodb.com/atlas), na AWS em N. Virginia. Desmarque *Preload sample dataset*, que ocupa boa parte dos 512 MB.
2. Em **Database & Network Access → Database Users**, crie um usuário com senha longa só de letras e números.
3. Em **IP Access List**, adicione `0.0.0.0/0` sem marcar a opção temporária. O IP de saída do Render muda, então a senha é a proteção do banco.
4. Em **Connect → Drivers → Python**, copie a conexão `mongodb+srv://...` e troque `<db_password>` pela senha.

### Render

1. Em **New → Web Service**, escolha o repositório.
2. Configure:

| Campo | Valor |
|---|---|
| Language | Docker |
| Branch | `main` |
| Region | Virginia (US East) |
| Instance Type | Free |
| Root Directory | vazio |
| Health Check Path | `/health` |

3. Em **Environment Variables**, crie `MONGO__CONNECTION_STRING` com a conexão do Atlas.
4. Clique em **Deploy Web Service**.

Cada merge na `main` publica uma nova versão.

### Manter acordado

No plano gratuito, o serviço [para depois de 15 minutos sem acessos](https://render.com/docs/faq), e a coleta para junto. Um monitor como o [cron-job.org](https://cron-job.org) chamando `https://quake-radar.onrender.com/health` a cada 10 minutos evita a pausa.

Não rode outra instância apontando para o mesmo banco ao mesmo tempo, como o servidor local: cada alerta seria gravado e enviado em dobro.

## Servidor próprio

Em um Linux com Docker, rode `docker compose up -d --build` e libere a porta 5000 no firewall. Os contêineres voltam sozinhos quando a máquina reinicia. A Oracle oferece VMs [Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), mas pode recolher as que ficam ociosas.
