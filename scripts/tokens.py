"""Threads 열쇠 관리 (GitHub Actions에서 실행).

exchange <code> : 승인 코드(threads-callback 페이지에 나온 것)를 60일짜리 열쇠로 바꿔서
                  그 계정의 저장소 비밀 값에 저장한다. 계정은 열쇠 주인(/me)으로 자동 판별.
refresh         : 두 계정의 Threads 열쇠를 새 60일짜리로 연장해서 다시 저장한다 (매달 1·15일, 실패 시 다음 날 재시도).
필요한 비밀 값 (이 저장소):
  THREADS_APP_SECRET  Threads 앱 시크릿 (WeightOfFacts Auto → 설정)
  GH_PAT              두 저장소의 Secrets 를 쓸 수 있는 GitHub 개인 열쇠
  THREADS_TOKEN               weight.of.facts 열쇠 (이 저장소에서 게시용)
  THREADS_TOKEN_GLIMPSE       glimpse_0.0 열쇠 사본 (연장용; 실제 게시는 PeekHumorAuto의 THREADS_TOKEN)
"""
import base64, json, os, sys, urllib.parse, urllib.request

APP_ID = "3100658136936633"
REDIRECT = "https://kimcj0414-ops.github.io/FactWeightAuto/threads-callback.html"
TH = "https://graph.threads.net"
SECRET = os.environ.get("THREADS_APP_SECRET", "")
PAT = os.environ.get("GH_PAT", "")
# 계정 → [(저장소, 비밀 값 이름), ...]
TARGETS = {
    "weight.of.facts": [("kimcj0414-ops/FactWeightAuto", "THREADS_TOKEN")],
    "glimpse_0.0": [("kimcj0414-ops/PeekHumorAuto", "THREADS_TOKEN"), ("kimcj0414-ops/FactWeightAuto", "THREADS_TOKEN_GLIMPSE")],
}
CURRENT = {"weight.of.facts": "THREADS_TOKEN", "glimpse_0.0": "THREADS_TOKEN_GLIMPSE"}


def http(method, url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url.split('?')[0]} -> {e.code}: {e.read().decode()[:300]}")


def set_secret(repo, name, value):
    from nacl import encoding, public
    h = {"Authorization": f"Bearer {PAT}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    key = http("GET", f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h)
    box = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    enc = base64.b64encode(box.encrypt(value.encode())).decode()
    http("PUT", f"https://api.github.com/repos/{repo}/actions/secrets/{name}",
         data=json.dumps({"encrypted_value": enc, "key_id": key["key_id"]}).encode(),
         headers=dict(h, **{"Content-Type": "application/json"}))
    print(f"  저장: {repo} / {name}")


def whoami(token):
    return http("GET", f"{TH}/v1.0/me?" + urllib.parse.urlencode({"fields": "username", "access_token": token})).get("username")


def save(token):
    user = whoami(token)
    if user not in TARGETS:
        raise SystemExit(f"모르는 계정이에요: {user}")
    for repo, name in TARGETS[user]:
        set_secret(repo, name, token)
    return user


def exchange(code):
    code = code.strip().rstrip("#_")
    short = http("POST", f"{TH}/oauth/access_token", {"client_id": APP_ID, "client_secret": SECRET,
                 "grant_type": "authorization_code", "redirect_uri": REDIRECT, "code": code})
    long = http("GET", f"{TH}/access_token?" + urllib.parse.urlencode(
        {"grant_type": "th_exchange_token", "client_secret": SECRET, "access_token": short["access_token"]}))
    user = save(long["access_token"])
    print(f"완료: @{user} 열쇠 저장 (약 {long.get('expires_in', 0)//86400}일)")


def refresh():
    ok = True
    for user, env in CURRENT.items():
        tok = os.environ.get(env, "")
        if not tok:
            print(f"@{user}: 지금 열쇠({env})가 없어 건너뜀"); continue
        try:
            new = http("GET", f"{TH}/refresh_access_token?" + urllib.parse.urlencode(
                {"grant_type": "th_refresh_token", "access_token": tok}))
            save(new["access_token"])
            print(f"@{user}: 연장 완료 (약 {new.get('expires_in', 0)//86400}일)")
        except Exception as e:
            ok = False; print(f"@{user}: 연장 실패 — {e}")
    return ok


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "refresh"
    if mode == "share-pat":  # 보관소 열쇠(GH_PAT)를 스치듯 어른 저장소에도 넣는다
        set_secret("kimcj0414-ops/PeekHumorAuto", "GH_PAT", PAT); sys.exit(0)
    if mode == "exchange":
        exchange(sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CODE", ""))
    else:
        sys.exit(0 if refresh() else 1)
