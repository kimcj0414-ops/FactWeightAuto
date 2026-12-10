"""스스로 이어 달리는 시계 (GitHub 예약 실행 대신).

GitHub 예약 실행(schedule)은 2026-12 기준 cron 한 줄당 하루 1번꼴, 그것도 8~15시간 늦게만 깨어난다
(30분마다로 적어도 하루 2번). 그래서 정해진 시각에 일을 시키는 시계를 직접 만든다:
  1) 다음 할 일 시각까지 잠든다 (한 번에 최대 5시간 30분 — GitHub 작업 한 번은 6시간까지).
  2) 시각이 되면 해당 작업(workflow_dispatch)을 깨운다.
  3) 다음 시계를 깨우고 끝난다. → 사슬처럼 계속 이어진다.
수동 실행(workflow_dispatch)은 지연 없이 바로 돌기 때문에 이 방식은 정확하다.
사슬이 끊겨도 예약 실행(하루 몇 번은 온다)이 다시 이어 붙인다.

환경변수 EVENTS: "HH:MM=작업파일:모드,HH:MM=작업파일:모드" (한국시간)
출력: GITHUB_OUTPUT 에 sleep(초), workflow, mode
"""
import datetime, os

KST = datetime.timezone(datetime.timedelta(hours=9))
CAP = 5 * 3600 + 30 * 60

def plan(now=None):
    now = now or datetime.datetime.now(KST)
    best = None
    for item in os.environ["EVENTS"].split(","):
        hm, job = item.strip().split("=")
        wf, mode = job.split(":")
        h, m = map(int, hm.split(":"))
        for d in (0, 1):
            t = (now + datetime.timedelta(days=d)).replace(hour=h, minute=m, second=0, microsecond=0)
            if t > now + datetime.timedelta(seconds=5):
                if best is None or t < best[0]:
                    best = (t, wf, mode)
                break
    t, wf, mode = best
    wait = (t - now).total_seconds()
    if wait > CAP:
        return int(CAP), "", "", t
    return int(wait), wf, mode, t

if __name__ == "__main__":
    s, wf, mode, t = plan()
    print(f"다음 할 일: {t:%m-%d %H:%M} {wf} {mode} / 이번엔 {s//60}분 잠든 뒤 " + ("그 작업을 깨움" if wf else "다음 시계만 깨움"))
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as f:
        f.write(f"sleep={s}\nworkflow={wf}\nmode={mode}\n")
