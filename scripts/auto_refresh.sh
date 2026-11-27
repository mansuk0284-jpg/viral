#!/bin/bash
# 주간 자동 갱신 드라이버 — 수집→병합→빌드→스모크 검증→배포까지 무인 실행.
# 등록: Windows 작업 스케줄러(주 1회, 로그온 세션 필요 — 헤디드 브라우저).
# 실패 시 푸시하지 않고 로그만 남긴다(깨진 화면을 배포하지 않는 원칙).
set -u
cd "C:/Users/admin/Desktop/viral"
export PYTHONUNBUFFERED=1
STAMP=$(date +%Y%m%d-%H%M)
LOG="artifacts/logs/auto-$STAMP.log"
exec > >(tee -a "$LOG") 2>&1
echo "===== auto_refresh 시작 $(date) ====="

# ⓪-00 스케줄 세션 환경 보정 — 작업 스케줄러에서 띄운 bash 는 HOME/GH 설정
#      경로가 비어 gh 가 "not logged in to any hosts"가 된다(2026-10-26 실측 —
#      9/21·10/7·10/26 자동 배포 403 유실의 공통 뿌리). 명시로 못박는다.
#      GH_CONFIG_DIR 는 Windows 형식 경로(gh.exe 는 네이티브 바이너리).
export HOME="${HOME:-/c/Users/admin}"
export GH_CONFIG_DIR="${GH_CONFIG_DIR:-C:/Users/admin/AppData/Roaming/GitHub CLI}"

# ⓪-0 배포 계정·주소 설정 — scripts/deploy.conf 한 곳에서 읽는다(계정 전환 대비)
source scripts/deploy.conf

# ⓪-a 네트워크 사전 점검 — 미연결이면 수집을 시작하지 않는다
#     (2026-10-12 실사고: 네트워크 단절로 전 채널이 헛돌며 0건 산출.
#      2026-11-02 실사고: 부팅 직후 기동 2초 만에 미연결 판정 즉사 — 최대 5분 대기로 완화)
NET_OK=0
for i in $(seq 1 20); do
  if curl -s --max-time 10 -o /dev/null https://www.naver.com; then NET_OK=1; break; fi
  echo "네트워크 대기 $i/20 ..."; sleep 15
done
if [ "$NET_OK" != "1" ]; then
  echo "!! 네트워크 미연결(5분 대기에도) — 수집을 시작하지 않고 종료합니다."
  exit 1
fi

# ⓪-b gh 로그인 확인 — 부팅 직후 keyring 지연 의심 시 60초 후 1회 재확인(2026-11-02 실측:
#     같은 사용자·같은 keyring 인데 이른 기동에서만 "not logged in"이 났다)
GHS=$(gh auth status --hostname github.com 2>&1 | head -2 | tail -1)
echo "gh 상태: $GHS"
if echo "$GHS" | grep -qi "not logged"; then
  echo "gh 미로그인으로 보임 — 60초 후 재확인"
  sleep 60
  echo "gh 상태(재확인): $(gh auth status --hostname github.com 2>&1 | head -2 | tail -1)"
fi

# ⓪ 푸시 계정 고정 — 2026-09-21 실사고: gh 에 두 계정이 저장돼 있어 자동 실행이
#    권한 없는 계정(mansuk7077-bro)으로 푸시를 시도, 403 으로 배포가 통째로 빠졌다.
gh auth switch --hostname github.com --user "$GH_USER" 2>/dev/null || true

# ① 수집+빌드 전체(범용 월 배치 — merge 다리·인스타 union 가드 포함)
bash scripts/refresh_all.sh
echo "----- 수집·빌드 배치 종료 $(date) -----"

# ② 스모크 검증 — 실패하면 배포 중단
python - <<'PY'
import sys
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright
import subprocess, time, os
# 로컬 서버 보장
try:
    import urllib.request
    urllib.request.urlopen("http://localhost:8765/", timeout=3)
except Exception:
    subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--directory", "web"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(3)
BAD = 0
with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=True)
    pg = br.new_page(viewport={"width": 1440, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
    for name, js in [("메인", None), ("다결", "window.openCafeAnalysis()"),
                     ("블로그", "window.openBlog()"), ("허브", "window.openStoreScope('롯데 부산본점')")]:
        pg.goto("http://localhost:8765/?smoke" + name, wait_until="networkidle")
        pg.wait_for_timeout(2200)
        if js:
            pg.evaluate(js); pg.wait_for_timeout(1300)
        w = pg.evaluate("()=>document.body.scrollWidth")
        big = pg.evaluate("()=>{const e=document.querySelector('.nsc-total b, .cx-sum-n b'); return e? e.innerText : '';}")
        ok = (w <= 1445) and not errs and (name == "메인" or big not in ("", "0"))
        print(("ok " if ok else "!! ") + name, "w=", w, "big=", big, "err=", len(errs))
        if not ok:
            BAD += 1
    br.close()
sys.exit(1 if BAD else 0)
PY
if [ $? -ne 0 ]; then
  echo "!! 스모크 실패 — 배포하지 않음. 로그: $LOG"
  exit 1
fi

# ②-b 자산 0 가드 — 어느 채널이든 total 0 이면 수집이 깨진 것(예: 인스타 세션
#     만료 0건 빌드, 2026-09-21 실사고). 깨진 화면을 배포하지 않는다.
python - <<'PY'
import io, re, sys, glob
sys.stdout.reconfigure(encoding='utf-8')
bad = []
for f in glob.glob("web/assets/*.js"):
    t = io.open(f, encoding="utf-8").read(4000)
    m = re.search(r'"total":\s*(\d+)', t)
    if m and int(m.group(1)) == 0:
        bad.append(f)
if bad:
    print("!! 자산 total 0:", ", ".join(bad))
    sys.exit(1)
print("자산 0 가드 통과")
PY
if [ $? -ne 0 ]; then
  echo "!! 자산 0 가드 실패 — 배포하지 않음. 로그: $LOG"
  exit 1
fi

# ③ 변경이 있으면 캐시버스터 증가 후 커밋·푸시·재트리거
if git diff --quiet -- web; then
  echo "웹 자산 변경 없음 — 배포 생략"
  exit 0
fi
python - <<'PY'
import io, re
p = "web/index.html"
t = io.open(p, encoding="utf-8").read()
cur = int(re.search(r"\?v=2026r(\d+)", t).group(1))
io.open(p, "w", encoding="utf-8").write(t.replace(f"2026r{cur}", f"2026r{cur+1}"))
print("cache-buster:", cur, "->", cur + 1)
PY
git add -A
git commit -q -m "data: 자동 주간 갱신 $(date +%Y-%m-%d) — auto_refresh

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
# 푸시 실패를 성공처럼 지나치지 않는다(2026-09-21: 403 인데 '푸시 완료'가 찍혔다).
# 403 이면 계정을 바로잡고 1회 재시도(2026-10-07: 초입 switch 가 무시된 채 403 유실).
if ! git push -q origin main; then
  gh auth switch --hostname github.com --user "$GH_USER" || true
  if ! git push -q origin main; then
    echo "!! git push 실패 — 자격증명/계정 확인 필요(커밋은 로컬에 남음). 배포 미완."
    exit 1
  fi
fi
sleep 8
git commit -q --allow-empty -m "chore: Pages 빌드 재트리거(auto)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
if ! git push -q origin main; then
  echo "!! 재트리거 push 실패 — 라이브 반영이 늦을 수 있음"
fi
echo "푸시 완료 — 라이브 반영 확인"
PAGES_URL="$PAGES_URL" python - <<'PY'
import io, os, re, time, urllib.request, sys
sys.stdout.reconfigure(encoding='utf-8')
want = re.search(r"\?v=(2026r\d+)", io.open("web/index.html", encoding="utf-8").read()).group(1)
for i in range(20):
    try:
        h = urllib.request.urlopen(os.environ.get("PAGES_URL", "https://mansuk0284-jpg.github.io/viral/") + "?a=%d" % i, timeout=20).read().decode("utf-8", "ignore")
        m = re.search(r"\?v=(2026r\d+)", h)
        if m and m.group(1) == want:
            print("LIVE", want); break
    except Exception:
        pass
    time.sleep(30)
else:
    print("!! 라이브 확인 실패(수동 점검 필요)")
PY
echo "===== auto_refresh 종료 $(date) ====="
