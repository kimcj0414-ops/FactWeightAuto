"""비공개 보관소(content-vault)에서 '지금 올릴 한 편'만 공개 저장소로 가져온다.

올리기 전 글은 보관소에만 두어서 남이 미리 볼 수 없게 한다(2026-12 사용자 요청).
인스타·Threads가 카드 그림을 공개 주소로 읽어 가야 해서, 올리는 그 순간에만 공개 저장소로 옮긴다.
보관소는 작업에서 ./vault 로 받아 둔다 (GH_PAT 로 checkout).
"""
import glob, json, os, shutil, subprocess, time

VAULT = os.environ.get("VAULT_DIR", "vault")


def _git(*a, cwd="."):
    subprocess.run(["git", *a], cwd=cwd, check=True)


def _push(paths, msg, cwd="."):
    _git("config", "user.name", os.environ.get("BOT_NAME", "bot"), cwd=cwd)
    _git("config", "user.email", "bot@users.noreply.github.com", cwd=cwd)
    _git("add", "-A", *paths, cwd=cwd)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=cwd).returncode == 0:
        return
    _git("commit", "-q", "-m", msg, cwd=cwd)
    for _ in range(3):
        if subprocess.run(["git", "pull", "--rebase", "-q"], cwd=cwd).returncode == 0 and \
           subprocess.run(["git", "push", "-q"], cwd=cwd).returncode == 0:
            return
        time.sleep(5)
    raise RuntimeError("푸시 실패")


def bring_fact():
    """보관소 fact/ 에서 승인된 다음 편 하나를 content/ 로 옮긴다. 옮긴 폴더 경로 또는 None."""
    for p in sorted(glob.glob(f"{VAULT}/fact/*/post.json")):
        src = os.path.dirname(p); name = os.path.basename(src)
        if json.load(open(p, encoding="utf-8")).get("status") != "approved" or os.path.exists(f"content/{name}"):
            continue
        shutil.copytree(src, f"content/{name}")
        _push([f"content/{name}"], f"올릴 글 가져오기: {name}")
        print(f"보관소에서 가져옴: {name}"); time.sleep(20)  # 그림 공개 주소가 열릴 때까지
        return f"content/{name}"
    return None


def bring_peek():
    """보관소 peek/ 에서 승인된 다음 세트 하나를 sets/ 로 옮긴다."""
    for p in sorted(glob.glob(f"{VAULT}/peek/*.json")):
        name = os.path.basename(p)[:-5]
        if json.load(open(p, encoding="utf-8")).get("status") != "approved" or os.path.exists(f"sets/{name}.json"):
            continue
        shutil.copy(p, f"sets/{name}.json")
        if os.path.isdir(f"{VAULT}/peek/{name}"):
            shutil.copytree(f"{VAULT}/peek/{name}", f"sets/{name}")
        _push([f"sets/{name}.json", f"sets/{name}"], f"올릴 세트 가져오기: {name}")
        print(f"보관소에서 가져옴: {name}"); time.sleep(20)
        return f"sets/{name}.json"
    return None


def save_comments(data):
    """모은 댓글은 공개 저장소가 아니라 보관소 comments/inbox.json 에 저장한다."""
    os.makedirs(f"{VAULT}/comments", exist_ok=True)
    with open(f"{VAULT}/comments/inbox.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    _push(["comments"], "댓글 모음 갱신", cwd=VAULT)
