# -*- coding: utf-8 -*-
"""전국 월별 혼인 건수 → web/assets/marriage.js (window.MARRIAGE)

다이렉트웨딩 화면 좌측 '수집 건수' 아래에 참조로 붙는다(2026-08-27 사용자 지시:
"기간 설정에 따라 해당 기간 혼인 건수 — 추정치도 좋고 과거는 공공기관 데이터").

■ 공식치(official) — 통계청(국가데이터처) 인구동향 보도자료. 수집 경로:
  - 2026-01 22,640(+12.4%) https://www.korea.kr/briefing/pressReleaseView.do?newsId=156750799
  - 2026-02 18,557(-4.2%)  https://eiec.kdi.re.kr/policy/materialView.do?num=279886
  - 2026-03 21,112(+10.1%) https://mods.go.kr/board.es?act=view&bid=204&list_no=445260
  - 2026-04 20,622(+9.0%)  https://eiec.kdi.re.kr/policy/materialView.do?num=283170
  - 2026-05 20,368(-6.4%)  https://www.ajunews.com/view/20260729091618236
  - 2026-06 21,075(+14.0%) / 2025-06 18,482(기사 병기 실측)
    https://newseyes.net/news/11794 (2026-09-08 확보)
  - 2026-07 22,282(+9.3%) — 1~7월 누적 146,656 보도에서 역산(1~6월 합 124,374
    차감), 기사 병기 "+9.3%·+1,890건"과 산술 정합. (2026-11-26 확보)
    https://news.mtn.co.kr/news-detail/2026092314061867960
  - 2026-08 19,218(-1.2%) — 1~8월 누적 165,874(+5.2%) 병기 검산 일치.
    https://www.koreancenter.or.kr/news/articleView.html?idxno=1430971
    (2026-09 발표분은 2026-11-26 기준 미색인 — 확인되면 추가)
  - 2025-02 19,370(+14.3%) / 2025-03 19,181(+11.5%)
    https://mods.go.kr/board.es?mid=a10301020300&bid=204&act=view&list_no=436139 외
  - 2025-09 18,462(+20.1%) https://mods.go.kr/board.es?mid=a10301010000&bid=204&act=view&list_no=439438
  - 전년동월비로 역산한 달(◇): 2025-01 20,142 / 2025-04 18,920 / 2025-05 21,760 /
    2024-02 16,947 / 2024-03 17,203 / 2024-09 15,372 — 공식 증감률에서 산술 역산.
  - 연간 확정: 2021 192,507 / 2022 191,690 / 2023 193,657 / 2024 222,412 /
    2025 240,326  https://datafact.org/population/marriage-divorce (KOSIS 집계)

■ 추정치(est) — 미발표 월. 방법을 그대로 각주로 화면에 알린다:
  - 2021~2025의 미확보 월 = (그 해 연간 공식치 − 확보 월 합) ÷ 미확보 월 수 (균등 배분)
  - 2026-09 이후 = 전년 동월값 × 2026 확정월 평균 증감률(+5.4%)
"""
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

OFFICIAL = {
    "2026-01": 22640, "2026-02": 18557, "2026-03": 21112,
    "2026-04": 20622, "2026-05": 20368, "2026-06": 21075,
    "2026-07": 22282, "2026-08": 19218,
    "2025-01": 20142, "2025-02": 19370, "2025-03": 19181,
    "2025-04": 18920, "2025-05": 21760, "2025-06": 18482, "2025-09": 18462,
    "2024-02": 16947, "2024-03": 17203, "2024-09": 15372,
}
ANNUAL = {2021: 192507, 2022: 191690, 2023: 193657, 2024: 222412, 2025: 240326}
YOY_2026 = 1.054          # 2026 확정 8개월 평균 증감률(+12.4 −4.2 +10.1 +9.0 −6.4 +14.0 +9.3 −1.2)

# ── 시도 비중(추정) — 지역 화면용(2026-08-27 확장 지시) ─────────────────
# 시도별 '월별 건수'는 공개 텍스트로 구할 수 없어(보도자료 첨부 HWP/PDF 안 표),
# 공식 근거 두 가지를 곱해 비중을 만든다:
#   ① 행안부 주민등록 시도 인구(2025, 천 명)  https://jumin.mois.go.kr/
#   ② 통계청 시도별 조혼인율 확보분 — 2025: 대전 6.1·서울 5.3·세종 5.1(전국 4.7)
#      2024: 경기 4.6·부산 3.5·경남 3.5(전국 4.4)
#      https://mods.go.kr/board.es?mid=a10301020300&act=view&bid=204&list_no=444103
#      https://www.korea.kr/news/policyNewsView.do?newsId=156679907
#   가중치 = 인구 × (조혼인율/전국율). 율 미확보 시도는 전국 평균 성향(=1.0)으로
#   두므로 **추정**이다 — 화면 라벨·툴팁에 그대로 밝힌다.
REGION_POP = {  # 천 명
    "서울": 9330, "부산": 3250, "대구": 2360, "인천": 3030, "광주": 1400,
    "대전": 1440, "울산": 1090, "세종": 392, "경기": 13690, "강원": 1520,
    "충북": 1590, "충남": 2140, "전북": 1740, "전남": 1770, "경북": 2540,
    "경남": 3220, "제주": 670,
}
REGION_RATE = {  # 시도 조혼인율 / 전국 조혼인율 (공식 확보분만)
    "대전": 6.1 / 4.7, "서울": 5.3 / 4.7, "세종": 5.1 / 4.7,
    "경기": 4.6 / 4.4, "부산": 3.5 / 4.4, "경남": 3.5 / 4.4,
}
LAST_EST = "2026-12"      # 화면 기간 상한까지 추정으로 채운다


def main():
    months = {}
    # 2021~2025: 확보월 = 공식, 나머지 = 연간 잔여 균등 배분
    for y in range(2021, 2026):
        known = {m: OFFICIAL[f"{y}-{m:02d}"] for m in range(1, 13)
                 if f"{y}-{m:02d}" in OFFICIAL}
        rest = [m for m in range(1, 13) if m not in known]
        pool = ANNUAL[y] - sum(known.values())
        base = pool // len(rest) if rest else 0
        for i, m in enumerate(rest):
            v = base + (1 if i < pool - base * len(rest) else 0)
            months[f"{y}-{m:02d}"] = {"n": v, "e": 1}
        for m, v in known.items():
            months[f"{y}-{m:02d}"] = {"n": v, "e": 0}
    # 2026: 발표월 = 공식, 이후 = 전년동월 × 평균 증감률
    for m in range(1, 13):
        ym = f"2026-{m:02d}"
        if ym in OFFICIAL:
            months[ym] = {"n": OFFICIAL[ym], "e": 0}
        elif ym <= LAST_EST:
            prev = months[f"2025-{m:02d}"]["n"]
            months[ym] = {"n": round(prev * YOY_2026), "e": 1}

    w = {r: REGION_POP[r] * REGION_RATE.get(r, 1.0) for r in REGION_POP}
    tot_w = sum(w.values())
    region_share = {r: round(w[r] / tot_w, 5) for r in w}

    data = {
        "months": months,
        "regionShare": region_share,
        "regionNote": ("시도 혼인은 추정 — 전국 공식 월별 × 시도 비중"
                       "(주민등록 인구 × 공식 조혼인율 보정, 율 미확보 시도는 전국 평균 성향)"),
        "src": "통계청(국가데이터처) 인구동향 월별 보도자료 · 연간 확정치(KOSIS)",
        "estNote": ("미발표 월은 추정 — 2021~2025는 연간 공식치의 잔여를 균등 배분, "
                    "2026년 9월 이후는 전년 동월 × 발표월 평균 증감률(+5.4%)"),
    }
    out = os.path.join(ROOT, "web", "assets", "marriage.js")
    io.open(out, "w", encoding="utf-8").write(
        "window.MARRIAGE = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    off = sum(1 for v in months.values() if not v["e"])
    print(f"혼인 통계 {len(months)}개월(공식 {off} · 추정 {len(months) - off}) → {out}")
    # 검산 — 연간 합이 공식 연간과 일치해야 한다
    for y in range(2021, 2026):
        s = sum(v["n"] for k, v in months.items() if k.startswith(str(y)))
        assert s == ANNUAL[y], (y, s, ANNUAL[y])
    print("연간 검산 OK:", {y: ANNUAL[y] for y in ANNUAL})


if __name__ == "__main__":
    main()
