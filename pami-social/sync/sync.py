#!/usr/bin/env python3
"""Sincroniza o Instagram e o TikTok da Pami com o Estúdio Social.

Usa só as APIs oficiais:
  - Instagram API com login do Instagram (graph.instagram.com)
  - TikTok Display API (open.tiktokapis.com)

Gera o arquivo pami-sync.json, que você envia no Estúdio Social
(Analisador → Sincronizar contas). Só usa a biblioteca padrão do Python 3.9+.

Comandos:
  python3 sync.py                     sincroniza as duas redes (padrão: últimos 120 dias)
  python3 sync.py --days 365          sincroniza mais histórico
  python3 sync.py --only ig           só Instagram (ou --only tt)
  python3 sync.py tiktok-link         mostra o link para autorizar o TikTok
  python3 sync.py tiktok-codigo URL   troca o código de autorização pelos tokens
"""
import json, sys, time, secrets, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG_PATH = HERE / "config.json"
OUT_PATH = HERE / "pami-sync.json"
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Sao_Paulo")
except Exception:  # Windows sem tzdata: Brasília é UTC-3 sem horário de verão
    TZ = timezone(timedelta(hours=-3))


class ApiError(Exception):
    pass


def load_cfg():
    if not CFG_PATH.exists():
        sys.exit(f"Não encontrei {CFG_PATH.name}. Copie config.example.json para config.json e preencha.")
    return json.loads(CFG_PATH.read_text(encoding="utf-8"))


def save_cfg(cfg):
    CFG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def http(method, url, params=None, data=None, headers=None, form=False):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    body = None
    headers = dict(headers or {})
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")
            if e.code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(2 ** attempt * 3)
                continue
            raise ApiError(f"HTTP {e.code} em {url.split('?')[0]}: {txt[:400]}")
        except urllib.error.URLError as e:
            if attempt < 3:
                time.sleep(2 ** attempt * 3)
                continue
            raise ApiError(f"Sem conexão com {url.split('?')[0]}: {e.reason}")


def local(dt):
    d = dt.astimezone(TZ)
    return d.strftime("%Y-%m-%d"), d.hour


def first_line(text, limit=160):
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line[:limit]
    return "Post sem legenda"


# ---------------------------------------------------------------- Instagram
def ig_refresh(cfg):
    ig = cfg["instagram"]
    got = ig.get("token_atualizado_em")
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(got)).days if got else 999
    if age < 20:
        return
    # o token precisa ter mais de 24 h e menos de 60 dias para ser renovado
    try:
        r = http("GET", "https://graph.instagram.com/refresh_access_token",
                 {"grant_type": "ig_refresh_token", "access_token": ig["access_token"]})
        ig["access_token"] = r["access_token"]
        ig["token_atualizado_em"] = datetime.now(timezone.utc).isoformat()
        save_cfg(cfg)
        print("  Token do Instagram renovado por mais 60 dias.")
    except ApiError as e:
        print(f"  Aviso: não consegui renovar o token do Instagram ({e}). Se ele venceu, gere outro no painel da Meta.")


def ig_insights(base, token, media_id, metrics):
    """Pede as métricas juntas; se a API recusar alguma, pede uma a uma."""
    def ask(ms):
        r = http("GET", f"{base}/{media_id}/insights", {"metric": ",".join(ms), "access_token": token})
        return {x["name"]: (x.get("values") or [{}])[0].get("value", x.get("total_value", {}).get("value")) for x in r.get("data", [])}
    try:
        return ask(metrics)
    except ApiError:
        out = {}
        for m in metrics:
            try:
                out.update(ask([m]))
            except ApiError:
                pass
        return out


def sync_ig(cfg, since):
    ig = cfg["instagram"]
    if not ig.get("access_token"):
        print("Instagram: sem access_token no config.json — pulando.")
        return [], []
    ig_refresh(cfg)
    base = f"https://graph.instagram.com/{ig.get('versao_api', 'v23.0')}"
    tok = ig["access_token"]
    me = http("GET", f"{base}/me", {"fields": "user_id,username,followers_count,media_count", "access_token": tok})
    print(f"Instagram: @{me.get('username')} · {me.get('followers_count')} seguidores")
    seg = []
    if me.get("followers_count") is not None:
        d, _ = local(datetime.now(timezone.utc))
        seg.append({"id": f"ig_seg_{d}", "plat": "ig", "date": d, "n": int(me["followers_count"])})
    posts, url = [], f"{base}/me/media"
    params = {"fields": "id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count",
              "limit": 50, "access_token": tok}
    while url:
        r = http("GET", url, params)
        params = None  # o link "next" já traz tudo
        stop = False
        for m in r.get("data", []):
            ts = datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            if ts < since:
                stop = True
                break
            kind, prod = m.get("media_type"), m.get("media_product_type")
            fmt = ("Stories" if prod == "STORY" else "Carrossel" if kind == "CAROUSEL_ALBUM"
                   else "Foto" if kind == "IMAGE" else "Reels")
            metrics = ["reach", "views", "saved", "shares", "follows"] if fmt != "Stories" else ["reach", "views", "shares", "follows"]
            ins = ig_insights(base, tok, m["id"], metrics)
            d, h = local(ts)
            posts.append({
                "id": f"ig_{m['id']}", "ext": m["id"], "plat": "ig", "date": d, "hour": h, "fmt": fmt,
                "title": first_line(m.get("caption")), "link": m.get("permalink"),
                "views": ins.get("views"), "reach": ins.get("reach"),
                "likes": m.get("like_count"), "comments": m.get("comments_count"),
                "shares": ins.get("shares"), "saves": ins.get("saved"), "follows": ins.get("follows"), "ret": None,
            })
        print(f"  {len(posts)} posts lidos…", end="\r")
        url = None if stop else r.get("paging", {}).get("next")
    print(f"  {len(posts)} posts do Instagram.        ")
    return posts, seg


# ---------------------------------------------------------------- TikTok
TT_TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
TT_SCOPES = "user.info.basic,user.info.stats,video.list"


def tt_store(cfg, r):
    if "access_token" not in r:
        raise ApiError(f"Resposta do TikTok sem token: {r}")
    tt = cfg["tiktok"]
    tt["access_token"] = r["access_token"]
    tt["refresh_token"] = r.get("refresh_token", tt.get("refresh_token"))
    tt["access_expira_em"] = time.time() + int(r.get("expires_in", 86400)) - 300
    tt["refresh_expira_em"] = time.time() + int(r.get("refresh_expires_in", 31536000))
    save_cfg(cfg)


def tt_token(cfg):
    tt = cfg["tiktok"]
    if tt.get("access_token") and tt.get("access_expira_em", 0) > time.time():
        return tt["access_token"]
    if not tt.get("refresh_token"):
        raise ApiError("TikTok ainda não autorizado. Rode: python3 sync.py tiktok-link")
    r = http("POST", TT_TOKEN, data={"client_key": tt["client_key"], "client_secret": tt["client_secret"],
                                     "grant_type": "refresh_token", "refresh_token": tt["refresh_token"]}, form=True)
    tt_store(cfg, r)
    return tt["access_token"]


def tiktok_link(cfg):
    tt = cfg["tiktok"]
    q = {"client_key": tt["client_key"], "scope": TT_SCOPES, "response_type": "code",
         "redirect_uri": tt["redirect_uri"], "state": secrets.token_urlsafe(8)}
    print("Abra este link logada no TikTok da Pami e autorize:\n")
    print("https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(q))
    print("\nDepois copie o endereço inteiro da página para onde o TikTok te mandar e rode:")
    print('  python3 sync.py tiktok-codigo "ENDEREÇO_COPIADO"')


def tiktok_code(cfg, arg):
    code = urllib.parse.parse_qs(urllib.parse.urlparse(arg).query).get("code", [arg])[0]
    tt = cfg["tiktok"]
    r = http("POST", TT_TOKEN, data={"client_key": tt["client_key"], "client_secret": tt["client_secret"],
                                     "code": code, "grant_type": "authorization_code",
                                     "redirect_uri": tt["redirect_uri"]}, form=True)
    tt_store(cfg, r)
    print("TikTok autorizado. Agora rode: python3 sync.py")


def sync_tt(cfg, since):
    tt = cfg["tiktok"]
    if not tt.get("client_key"):
        print("TikTok: sem client_key no config.json — pulando.")
        return [], []
    hdr = {"Authorization": f"Bearer {tt_token(cfg)}"}
    u = http("GET", "https://open.tiktokapis.com/v2/user/info/",
             {"fields": "open_id,display_name,username,follower_count,video_count"}, headers=hdr)
    user = (u.get("data") or {}).get("user", {})
    print(f"TikTok: {user.get('display_name')} · {user.get('follower_count')} seguidores")
    seg = []
    if user.get("follower_count") is not None:
        d, _ = local(datetime.now(timezone.utc))
        seg.append({"id": f"tt_seg_{d}", "plat": "tt", "date": d, "n": int(user["follower_count"])})
    fields = "id,title,video_description,create_time,duration,share_url,view_count,like_count,comment_count,share_count"
    posts, cursor, more = [], None, True
    while more:
        body = {"max_count": 20}
        if cursor:
            body["cursor"] = cursor
        r = http("POST", "https://open.tiktokapis.com/v2/video/list/", {"fields": fields}, data=body, headers=hdr)
        err = r.get("error", {})
        if err.get("code") not in (None, "ok"):
            raise ApiError(f"TikTok: {err}")
        data = r.get("data", {})
        for v in data.get("videos", []):
            ts = datetime.fromtimestamp(int(v["create_time"]), timezone.utc)
            if ts < since:
                more = False
                break
            d, h = local(ts)
            posts.append({
                "id": f"tt_{v['id']}", "ext": v["id"], "plat": "tt", "date": d, "hour": h,
                "fmt": "Vídeo" if v.get("duration") else "Fotos",
                "title": first_line(v.get("title") or v.get("video_description")), "link": v.get("share_url"),
                "views": v.get("view_count"), "reach": None, "likes": v.get("like_count"),
                "comments": v.get("comment_count"), "shares": v.get("share_count"),
                "saves": None, "follows": None, "ret": None,
            })
        cursor = data.get("cursor")
        more = more and bool(data.get("has_more"))
        print(f"  {len(posts)} vídeos lidos…", end="\r")
    print(f"  {len(posts)} vídeos do TikTok.        ")
    return posts, seg


def main(argv):
    cfg = load_cfg()
    if argv and argv[0] == "tiktok-link":
        return tiktok_link(cfg)
    if argv and argv[0] == "tiktok-codigo":
        if len(argv) < 2:
            sys.exit('Uso: python3 sync.py tiktok-codigo "ENDEREÇO_COPIADO"')
        return tiktok_code(cfg, argv[1])
    days = int(argv[argv.index("--days") + 1]) if "--days" in argv else 120
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    since = datetime.now(timezone.utc) - timedelta(days=days)
    posts, seg, erros = [], [], []
    for plat, fn in (("ig", sync_ig), ("tt", sync_tt)):
        if only and only != plat:
            continue
        try:
            p, s = fn(cfg, since)
            posts += p
            seg += s
        except ApiError as e:
            erros.append(f"{'Instagram' if plat == 'ig' else 'TikTok'}: {e}")
    out = {"fonte": "pami-sync", "gerado_em": datetime.now(TZ).isoformat(timespec="minutes"),
           "dias": days, "posts": posts, "seg": seg}
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"\nPronto: {len(posts)} posts e {len(seg)} registros de seguidores em {OUT_PATH}")
    print("Envie esse arquivo no Estúdio Social → Analisador → Sincronizar contas.")
    for e in erros:
        print("ERRO —", e)
    if erros:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
