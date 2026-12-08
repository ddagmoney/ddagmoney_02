# Como conectar o Instagram e o TikTok da Pami (APIs oficiais)

O Estúdio Social recebe os dados por um arquivo, o `pami-sync.json`. Quem gera esse arquivo é o script `sync.py`, que roda no seu computador e conversa direto com a Meta e com o TikTok. As chaves ficam só no seu computador, no arquivo `config.json`, que nunca vai para o GitHub.

Você faz a configuração uma única vez (cerca de 1 hora, mais a espera do TikTok). Depois, toda semana: rodar o script → enviar o arquivo no Estúdio Social.

> Os nomes dos menus da Meta e do TikTok mudam com frequência. Se algum botão não estiver exatamente com o nome abaixo, procure o equivalente.

---

## 0. Antes de tudo

- **Python 3.9 ou mais novo** instalado no computador (python.org). No Windows, marque "Add Python to PATH" na instalação.
- Baixe a pasta `pami-social/sync` do repositório.
- Copie `config.example.json` para `config.json` (na mesma pasta). É nele que você vai colar as chaves.

---

## 1. Instagram (API do Instagram com login do Instagram)

O que é preciso: a conta da Pami tem que ser **profissional** (Criador de conteúdo ou Empresa). Nesse modo **não é preciso** ter Página do Facebook.

1. No app do Instagram: Configurações → Tipo de conta e ferramentas → **Mudar para conta profissional** (se ainda não for).
2. Acesse **developers.facebook.com** com o Facebook da Pami (ou de quem vai administrar) e cadastre-se como desenvolvedora.
3. **Meus apps → Criar app**. No caso de uso, escolha a opção de **Instagram** (algo como "Gerenciar mensagens e conteúdo no Instagram"). Tipo: Empresa.
4. Dentro do app, abra **Instagram → Configuração da API com login do Instagram**.
5. Na etapa **Gerar tokens de acesso**, clique em **Adicionar conta** e entre com o Instagram da Pami. Aceite as permissões, principalmente:
   - `instagram_business_basic`
   - `instagram_business_manage_insights`
6. Clique em **Gerar token** ao lado da conta e copie o token.
7. Cole no `config.json`, em `instagram.access_token`. Em `token_atualizado_em`, coloque a data de hoje assim: `2026-12-08T00:00:00+00:00`.

Notas:
- O app pode ficar em **modo de desenvolvimento**: para ler a própria conta não precisa de análise da Meta.
- O token vale 60 dias. **O script renova sozinho** sempre que roda, desde que você rode pelo menos uma vez a cada ~50 dias. Se ele vencer, é só gerar outro no passo 6.
- Se a Meta reclamar da versão da API, troque `versao_api` no `config.json` pela versão mais recente que aparece no painel (ex.: `v24.0`).

O que vem do Instagram: data e hora, formato (Reels, Carrossel, Foto), legenda, link, visualizações, alcance, curtidas, comentários, compartilhamentos, salvamentos, novos seguidores por post (quando a Meta libera) e o total de seguidores.

---

## 2. TikTok (Display API)

1. Acesse **developers.tiktok.com** e entre com uma conta TikTok (pode ser a da Pami).
2. **Manage apps → Connect an app**. Preencha nome (ex.: "Estúdio Social Pami"), ícone, categoria e descrição.
3. Em **Platforms**, marque **Web** e informe o site da Pami (precisa ser `https://`).
4. Em **Products**, adicione **Login Kit**. Em **Redirect URI**, coloque uma página `https://` do site da Pami (ex.: `https://sitedapami.com.br/`). Pode ser a página inicial: só serve para o TikTok devolver um código no endereço.
5. Em **Scopes**, ative: `user.info.basic`, `user.info.stats`, `video.list`.
6. Para começar sem esperar aprovação, use o **Sandbox**: crie um sandbox para o app e, em **Target users**, adicione a conta TikTok da Pami. (Para usar fora do sandbox, envie o app para revisão; costuma levar alguns dias.)
7. Copie o **Client key** e o **Client secret** (do sandbox, se estiver usando o sandbox) para o `config.json`, e a mesma Redirect URI do passo 4 em `tiktok.redirect_uri`.
8. No terminal, dentro da pasta `sync`:
   ```bash
   python3 sync.py tiktok-link
   ```
   Abra o link mostrado, **logada no TikTok da Pami**, e autorize.
9. O TikTok vai abrir o site da Pami com `?code=...` no endereço. Copie o endereço inteiro e rode:
   ```bash
   python3 sync.py tiktok-codigo "ENDEREÇO_COPIADO"
   ```
   O código vale poucos minutos: faça esse passo logo em seguida.

Pronto: o script guarda os tokens e renova sozinho (o de renovação vale 1 ano).

O que vem do TikTok: data e hora, legenda, link, visualizações, curtidas, comentários, compartilhamentos e total de seguidores. **A API oficial não entrega** salvamentos, alcance, retenção nem novos seguidores por vídeo. Se quiser esses números, preencha à mão no Analisador (Editar post) ou importe o CSV do TikTok Studio: a sincronização não apaga o que você preencheu.

---

## 3. Toda semana

```bash
python3 sync.py
```

(No Windows, use `python` no lugar de `python3`.)

Depois, no Estúdio Social: **Analisador → Sincronizar contas → Escolher pami-sync.json**.

Opções:
- `python3 sync.py --days 365` traz um ano de histórico (use na primeira vez).
- `python3 sync.py --only ig` ou `--only tt` sincroniza só uma rede.

Registre os seguidores sempre pelo script: cada execução grava o total do dia, e é isso que desenha a curva de crescimento.

---

## Problemas comuns

| Mensagem | O que fazer |
|---|---|
| `HTTP 190` / token inválido (Instagram) | O token venceu. Gere outro no painel da Meta (passo 1.6). |
| `Invalid OAuth access token` com conta pessoal | A conta precisa ser profissional (passo 1.1). |
| `TikTok ainda não autorizado` | Rode os passos 2.8 e 2.9. |
| `invalid_grant` no TikTok | O código expirou ou já foi usado. Gere um link novo (2.8). |
| `scope_not_authorized` no TikTok | Faltou ativar um escopo (2.5) ou adicionar a conta da Pami ao sandbox (2.6). Depois refaça 2.8 e 2.9. |

**Segurança:** nunca envie o `config.json` para ninguém nem para o GitHub (o `.gitignore` já impede). Ele dá acesso às métricas das contas.
