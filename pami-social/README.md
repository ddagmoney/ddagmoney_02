# Pami · Estúdio Social

Painel, analisador e advisor de conteúdo para o TikTok e o Instagram da Pami. É uma página HTML só (`index.html`), sem build.

- **Painel**: seguidores, alcance, engajamento, salvamentos, compartilhamentos, metas, engajamento por formato e por pilar, mapa de melhores dias e horários, ranking de posts.
- **Analisador**: cadastro e edição de posts, importação de CSV (Instagram Insights, TikTok Studio, Metricool, mLabs), registro de seguidores, score de 0 a 100 por post, nota para legenda ou roteiro, backup em JSON.
- **Advisor**: diagnóstico automático, plano para os próximos 7 dias, banco de ganchos por pilar e estrategista de IA (quando aberto no Claude).

Abra `index.html` no navegador para usar localmente. Os dados ficam no navegador (ou na sua conta, na versão publicada no Claude).

## Conectar as contas (APIs oficiais)

A pasta `sync/` tem o script `sync.py`, que lê o Instagram (API do Instagram com login do Instagram) e o TikTok (Display API) e gera `pami-sync.json`. No Estúdio Social: Analisador → Sincronizar contas. Passo a passo em [`sync/COMO-CONECTAR.md`](sync/COMO-CONECTAR.md).
