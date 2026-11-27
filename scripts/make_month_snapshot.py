#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""월간 현황 HTML 저장본 생성기(2026-11-26 신설).

web/assets/*.js (빌드 산출)에서 지정 월의 채널별 수치를 **독립 재계산 없이
화면과 같은 자산에서** 뽑아, 오프라인에서 열리는 단일 HTML 파일로 저장한다.
- 잣대 3종(혼수 바이럴 / 생활 커뮤니티 / 매장 평가)은 절대 합산하지 않는다.
- 표본 10건 미만이면 퍼센트를 적지 않는다. 비교 문장은 삼지선다(빠름/비슷/느림).
- 유튜브·오늘의집 게시월은 추정, 인스타 최근 월은 산정 불가 — 그대로 밝힌다.

사용: python scripts/make_month_snapshot.py 2026-11 2026-11-26
산출: artifacts/{YYYYMMDD}-{M}월현황-저장본.html
"""
import io
import json
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load(name):
    t = io.open(os.path.join(ROOT, "web", "assets", name + ".js"), encoding="utf-8").read()
    t = re.sub(r"^\s*/\*.*?\*/\s*", "", t, flags=re.S)
    m = re.match(r"\s*(?:window\.)?[\w$.]+\s*=\s*", t)
    return json.loads(t[m.end():].rstrip().rstrip(";"))


def fmt(n):
    return f"{n:,}"


def pct(part, whole):
    """표본 10건 미만이면 퍼센트를 만들지 않는다(원칙)."""
    if whole is None or whole < 10:
        return ""
    return f"({part * 100 // whole}%)"


def duo(s, l):
    """삼성 왼쪽(파랑)·LG 오른쪽(빨강) 비교 막대. 수치는 막대 아래 양 끝."""
    tot = (s or 0) + (l or 0)
    sw = 50 if tot == 0 else max(4, round(s / tot * 100)) if s else 0
    lw = 100 - sw if tot else 50
    return f"""
    <div class="duo">
      <div class="duo-names"><span class="sN">삼성</span><span class="lN">LG</span></div>
      <div class="duo-bar"><span class="sB" style="width:{sw}%"></span><span class="lB" style="width:{lw}%"></span></div>
      <div class="duo-nums"><span class="sN">{fmt(s)}건 {pct(s, tot)}</span><span class="lN">{fmt(l)}건 {pct(l, tot)}</span></div>
    </div>"""


def pace_word(cur, days_passed, days_total, prev):
    """당월 페이스 vs 전월 — ±15% 문턱 삼지선다. 둘 다 3건 미만이면 보합."""
    if cur < 3 and (prev or 0) < 3:
        return "전월과 비슷한 수준(표본 작음)"
    if not prev:
        return "전월 집계 없음"
    pace = cur / max(1, days_passed) * days_total
    r = pace / prev
    if r > 1.15:
        return f"월말 페이스 약 {fmt(round(pace))}건 — 10월({fmt(prev)}건)보다 빠른 흐름"
    if r < 0.85:
        return f"월말 페이스 약 {fmt(round(pace))}건 — 10월({fmt(prev)}건)보다 느린 흐름"
    return f"월말 페이스 약 {fmt(round(pace))}건 — 10월({fmt(prev)}건)과 비슷한 흐름"


def main():
    ym = sys.argv[1] if len(sys.argv) > 1 else "2026-11"
    asof = sys.argv[2] if len(sys.argv) > 2 else date.today().isoformat()
    y, m = map(int, ym.split("-"))
    days_total = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    days_passed = int(asof.split("-")[2]) if asof.startswith(ym) else days_total
    prev_ym = f"{y}-{m-1:02d}" if m > 1 else f"{y-1}-12"

    C = load("cafe-data"); B = load("blog"); J = load("jwedding")
    Y = load("youtube"); I = load("instagram"); O = load("ohou")
    N = load("naver-review"); A = load("affiliate-ads")

    # ── ① 혼수 바이럴 채널 ──────────────────────────────────────────────
    def row_of(months, key):
        for r in months:
            if r[0] == key:
                return r
        return None

    cafe = row_of(C["months"], ym) or [ym, 0, 0, 0]
    cafe_prev = row_of(C["months"], prev_ym) or [prev_ym, 0, 0, 0]
    blog = (B.get("mon") or {}).get(ym) or {"n": 0, "s": 0, "l": 0, "sp": 0, "os": 0, "ol": 0}
    jwed = row_of(J["months"], ym) or [ym, 0, 0, 0]
    yt_n = sum(1 for v in Y.get("vids") or [] if v.get("ym") == ym)
    ohou = (O.get("mon") or {}).get(ym) or {"n": 0, "s": 0, "l": 0}
    insta_has = ym in (I.get("months") or [])
    insta_n = 0  # 최근 월 ym 결측(상대 날짜) — 산정 불가로 다룬다

    hero = cafe[1] + blog["n"] + jwed[1] + yt_n + ohou["n"] + insta_n

    # 다결 11월 지점 상위(지점 특정 후기 수, 양사 합산 — storeDetail 상위 매장 표본)
    tops = []
    for name, sd in (C.get("storeDetail") or {}).items():
        r = row_of(sd.get("mon") or [], ym)
        if r and r[1] > 0:
            tops.append((name, r[1]))
    tops.sort(key=lambda x: -x[1])
    tops = tops[:6]

    # ── ③ 매장 평가(네이버 리뷰) — 월 표본 집계 ────────────────────────
    nr_s = nr_l = nr_book = nr_rows = 0
    trunc = []  # 당월이 150행 캡에 잘렸을 수 있는 매장
    cum_s = cum_l = 0
    for st in (N.get("stores") or {}).values():
        b = st.get("brand")
        if b == "삼성":
            cum_s += st.get("total") or 0
        elif b == "LG":
            cum_l += st.get("total") or 0
        rows = st.get("rows") or []
        mine = [r for r in rows if r[0] == ym]
        if not mine:
            continue
        nr_rows += len(mine)
        nr_book += sum(1 for r in mine if r[1] == "예약")  # via 는 예약/영수증 등 — '예약'만 센다
        if b == "삼성":
            nr_s += len(mine)
        elif b == "LG":
            nr_l += len(mine)
        if len(rows) >= 150 and min(r[0] for r in rows) == ym:
            trunc.append(st.get("name") or "")
    roster = N.get("roster") or {}
    book_txt = (f"예약 후 방문 인증 {fmt(nr_book)}건 {pct(nr_book, nr_rows)}"
                if nr_rows else "집계할 표본 없음")

    # ── ② 생활 커뮤니티(제휴카페) ───────────────────────────────────────
    aff = (A.get("mon") or {}).get(ym) or {}
    aff_n = aff.get("n", 0)
    aff_comp = aff.get("ad_comp", 0)
    aff_own = aff.get("ad_own", 0) + aff.get("cust_own", 0)

    # ── 이 달의 포인트(실데이터 경계 가드) ──────────────────────────────
    pts = []
    if cafe[1]:
        d = cafe[2] - cafe[3]
        w = "삼성이 앞서는" if d > 0 else ("LG가 앞서는" if d < 0 else "양사 같은 수준의")
        pts.append(f"다이렉트웨딩 {m}월은 {fmt(cafe[1])}건 — 삼성 {fmt(cafe[2])}건, LG {fmt(cafe[3])}건으로 {w} 구간입니다.")
        pts.append("다이렉트웨딩 " + pace_word(cafe[1], days_passed, days_total, cafe_prev[1]) + "입니다.")
    if blog["n"]:
        bd = blog.get("os", 0) - blog.get("ol", 0)
        bw = "삼성이 앞섭니다" if bd > 0 else ("LG가 앞섭니다" if bd < 0 else "양사 같은 수준입니다")
        pts.append(f"블로그 내돈내산 글은 삼성 {fmt(blog.get('os', 0))}건, LG {fmt(blog.get('ol', 0))}건 — {bw}. 체험단·협찬 게시물 {fmt(blog.get('sp', 0))}건은 별도 집계했습니다.")
    if nr_s or nr_l:
        rd = nr_s - nr_l
        rw = "삼성이 많습니다" if rd > 0 else ("LG가 많습니다" if rd < 0 else "양사 같은 수준입니다")
        pts.append(f"{m}월 방문자 리뷰(최근 150행 표본)는 삼성 {fmt(nr_s)}건, LG {fmt(nr_l)}건 — {rw}.")
    if aff_n:
        pts.append(f"제휴카페의 {m}월 가전 글은 {fmt(aff_n)}건입니다. 경쟁 유통 마케팅 노출 {fmt(aff_comp)}건, 당사 관련 {fmt(aff_own)}건.")
    if tops:
        pts.append(f"다이렉트웨딩에서 {m}월 지점 특정 후기가 가장 많은 곳은 {tops[0][0]}({fmt(tops[0][1])}건)입니다.")

    built = {k: v.get("built", "") for k, v in
             (("다결", C), ("블로그", B), ("제이웨딩", J), ("유튜브", Y),
              ("인스타", I), ("오늘의집", O), ("리뷰", N), ("제휴", A)) if isinstance(v, dict)}

    tops_html = "".join(
        f"<tr><td>{i+1}</td><td>{n}</td><td class='r'>{fmt(c)}건</td></tr>"
        for i, (n, c) in enumerate(tops)) or "<tr><td colspan='3'>해당 월 지점 특정 후기 없음</td></tr>"

    insta_txt = (f"{fmt(insta_n)}건" if insta_has else
                 "산정 불가 — 인스타는 게시일을 상대 표기로만 주어 최근 월 건수를 만들 수 없습니다. 누적 "
                 + fmt(I.get("total", 0)) + "건(개인 " + fmt((I.get("personal") or {}).get("n", 0))
                 + "건 · 판매자 " + fmt((I.get("biz") or {}).get("n", 0)) + "건)")

    html = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{m}월 바이럴 현황</title>
<style>
:root {{ --s:#2563eb; --l:#dc2626; --ink:#16233b; --sub:#5b6b85; --line:#e3e8f1; --bg:#f4f6fa; --card:#fff; }}
* {{ box-sizing:border-box; margin:0; }}
body {{ font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif; background:var(--bg); color:var(--ink);
       padding:28px 16px 40px; line-height:1.55; }}
.wrap {{ max-width:1080px; margin:0 auto; }}
h1 {{ font-size:27px; font-weight:900; letter-spacing:-.5px; }}
.meta {{ color:var(--sub); font-size:13.5px; margin:6px 0 22px; }}
.hero {{ background:linear-gradient(135deg,#1d2b50,#2b3f77); color:#fff; border-radius:14px;
        padding:22px 26px; margin-bottom:18px; }}
.hero b {{ font-size:34px; font-weight:900; }}
.hero .sub {{ opacity:.82; font-size:13.5px; margin-top:4px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 20px; }}
.card h2 {{ font-size:16.5px; font-weight:800; margin-bottom:4px; }}
.tag {{ display:inline-block; font-size:11.5px; font-weight:700; color:var(--sub);
       background:#eef2f8; border-radius:20px; padding:2px 10px; margin-left:6px; vertical-align:2px; }}
.big {{ font-size:25px; font-weight:900; margin:6px 0 2px; }}
.note {{ color:var(--sub); font-size:12.5px; margin-top:8px; }}
.duo {{ margin:10px 0 2px; }}
.duo-names,.duo-nums {{ display:flex; justify-content:space-between; font-size:12.5px; font-weight:700; }}
.duo-nums {{ margin-top:4px; }}
.sN {{ color:var(--s); }} .lN {{ color:var(--l); }}
.duo-bar {{ display:flex; height:14px; border-radius:7px; overflow:hidden; background:#eef1f6; margin-top:4px; }}
.sB {{ background:var(--s); }} .lB {{ background:var(--l); }}
table {{ width:100%; border-collapse:collapse; font-size:13.5px; margin-top:8px; }}
td,th {{ padding:5px 6px; border-bottom:1px solid var(--line); text-align:left; }}
td.r {{ text-align:right; font-weight:700; }}
.pts {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 22px; margin-top:16px; }}
.pts h2 {{ font-size:16.5px; font-weight:800; margin-bottom:8px; }}
.pts li {{ margin:6px 0 6px 18px; font-size:14.5px; }}
.foot {{ color:var(--sub); font-size:12px; margin-top:22px; border-top:1px solid var(--line); padding-top:12px; }}
.sec {{ font-size:14px; font-weight:800; color:var(--sub); margin:22px 0 10px; }}
</style></head><body><div class="wrap">
<h1>가전 바이럴 통합 모니터링 — {y}년 {m}월 현황</h1>
<div class="meta">기간 {ym}-01 ~ {asof} 수집 시점 기준 · 저장본 생성 {asof} · 라이브: mansuk0284-jpg.github.io/viral</div>

<div class="hero"><b>{fmt(hero)}건</b> <span style="font-size:15px">— {m}월 혼수 바이럴 센싱(채널 줄 합)</span>
<div class="sub">다이렉트웨딩 {fmt(cafe[1])} · 블로그 {fmt(blog['n'])} · 제이웨딩 {fmt(jwed[1])} · 유튜브 {fmt(yt_n)}(게시월 추정) · 오늘의집 {fmt(ohou['n'])}(게시월 추정) · 인스타 제외(최근 월 산정 불가)</div></div>

<div class="sec">잣대 ① 혼수 바이럴 — 결혼하며 구매한 가전 후기</div>
<div class="grid">
<div class="card"><h2>다이렉트웨딩<span class="tag">정본 · 최대 소스</span></h2>
<div class="big">{fmt(cafe[1])}건</div>{duo(cafe[2], cafe[3])}
<div class="note">{pace_word(cafe[1], days_passed, days_total, cafe_prev[1])} · 누적 {fmt(C['total'])}건</div></div>

<div class="card"><h2>네이버 블로그</h2>
<div class="big">{fmt(blog['n'])}건</div>{duo(blog.get('os', 0), blog.get('ol', 0))}
<div class="note">막대는 내돈내산 글 기준 · 체험단·협찬 게시물 {fmt(blog.get('sp', 0))}건 별도 집계 · 누적 {fmt(B['total'])}건</div></div>

<div class="card"><h2>제이웨딩<span class="tag">표본 작음</span></h2>
<div class="big">{fmt(jwed[1])}건</div>{duo(jwed[2], jwed[3])}
<div class="note">다른 채널보다 표본이 훨씬 작습니다 — 매장·담당자 지목에 무게 · 누적 {fmt(J['total'])}건</div></div>

<div class="card"><h2>유튜브<span class="tag">게시월 추정</span></h2>
<div class="big">{fmt(yt_n)}편</div>
<div class="note">업로드일이 상대 표기라 월 환산은 근삿값 · 누적 {fmt(Y['total'])}편 · 조회수 합 {fmt(Y.get('views', 0))}회</div></div>

<div class="card"><h2>오늘의집<span class="tag">게시월 추정</span></h2>
<div class="big">{fmt(ohou['n'])}건</div>{duo(ohou.get('s', 0), ohou.get('l', 0))}
<div class="note">게시일 추정 보정 포함 · 매장 단서는 사실상 없음 · 누적 {fmt(O['total'])}건</div></div>

<div class="card"><h2>인스타그램<span class="tag">건수만</span></h2>
<div class="big" style="font-size:17px">{insta_txt}</div>
<div class="note">판매자 홍보는 지우지 않고 갈라 표시합니다 · 조회수를 주지 않는 채널</div></div>
</div>

<div class="sec">다이렉트웨딩 {m}월 지점 특정 후기 상위 <span style="font-weight:600">(양사 합산 · 상위 매장 표본)</span></div>
<div class="card"><table><tr><th>순위</th><th>지점</th><th style="text-align:right">후기</th></tr>{tops_html}</table></div>

<div class="sec">잣대 ③ 매장 평가 — 네이버 플레이스 방문자 리뷰 <span style="font-weight:600">(혼수 합계와 합산하지 않음)</span></div>
<div class="grid">
<div class="card"><h2>{m}월 리뷰 유입<span class="tag">최근 150행 표본</span></h2>
<div class="big">{fmt(nr_s + nr_l)}건</div>{duo(nr_s, nr_l)}
<div class="note">{book_txt} · 예약 건수 자체는 외부에서 볼 수 없어 인증 표기만 셉니다{(' · 당월이 표본 캡에 잘렸을 수 있는 매장 ' + fmt(len(trunc)) + '곳') if trunc else ''}</div></div>
<div class="card"><h2>누적 리뷰<span class="tag">네이버 집계</span></h2>
<div class="big">{fmt(cum_s + cum_l)}건</div>{duo(cum_s, cum_l)}
<div class="note">수집 {fmt(roster.get('got', 0))}곳 / 명부 {fmt(roster.get('total', 0))}개점{(' · 미수집 ' + ', '.join(roster.get('miss', [])[:4])) if roster.get('miss') else ''}</div></div>
</div>

<div class="sec">잣대 ② 생활 커뮤니티 — 회사 제휴카페 84곳 <span style="font-weight:600">(혼수 합계와 합산하지 않음)</span></div>
<div class="card"><h2>{m}월 가전 글<span class="tag">전량 집계</span></h2>
<div class="big">{fmt(aff_n)}건</div>
<div class="note">경쟁 유통 마케팅 노출 {fmt(aff_comp)}건 · 당사 관련 {fmt(aff_own)}건 · 누적 {fmt(A.get('total', 0))}건</div></div>

<div class="pts"><h2>이 달의 포인트</h2><ul>{''.join(f'<li>{p}</li>' for p in pts)}</ul></div>

<div class="foot">모든 수치는 표본 기준 추정치입니다(전수 아님). 잣대 ①②③은 묻는 것이 달라 서로 합산하지 않습니다.
매장 비교는 백화점 입점 삼성스토어 vs LG전자 기준입니다. 자산 기준일: {' · '.join(f'{k} {v}' for k, v in built.items() if v)}</div>
</div></body></html>"""

    stamp = asof.replace("-", "")
    out = os.path.join(ROOT, "artifacts", f"{stamp}-{m}월현황-저장본.html")
    io.open(out, "w", encoding="utf-8").write(html)
    print("저장:", out)
    print(f"요약: 센싱 {hero}건 (다결 {cafe[1]} · 블로그 {blog['n']} · 제이 {jwed[1]} · 유튜브 {yt_n} · 오늘의집 {ohou['n']})")
    print(f"리뷰 {ym}: 삼성 {nr_s} · LG {nr_l} · 예약인증 {nr_book} / 제휴 {aff_n}건")


if __name__ == "__main__":
    main()
