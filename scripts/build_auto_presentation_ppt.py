from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


BASE_DIR = Path(r"d:\gitwork\CI-Auto-Insight-Engine")
OUTPUT_PPTX = BASE_DIR / "자동차구매전환_발표자료_ko_executive.pptx"

NAVY = RGBColor(18, 57, 95)
NAVY2 = RGBColor(27, 78, 126)
CREAM = RGBColor(245, 239, 229)
WHITE = RGBColor(255, 255, 255)
INK = RGBColor(20, 37, 61)
MUTED = RGBColor(98, 112, 128)
GOLD = RGBColor(229, 180, 79)
ORANGE = RGBColor(232, 131, 75)
SOFT = RGBColor(237, 243, 247)
LINE = RGBColor(215, 224, 232)


SLIDES = [
    {
        "kind": "cover",
        "title": "구매의향 데이터를 활용한 구매 예측",
        "subtitle": "반복조사 기반 자동차 구매전환 예측 연구",
        "message": "설문 응답이 실제 미래 구매를 예측할 수 있는지 검증한 작업.\n \n관심 차종 정보와 고객 특성을 함께 봐야 실무에 활용 가능",
        "stats": [("674,658", "전체 respondent-year"), ("406,787", "전체 응답자 수"), ("102,265", "최종 linked 분석 행")],
    },
    {
        "kind": "three",
        "title": "연구문제",
        "cards": [
            ("질문 1", "올해 조사에서 확인한 구매의향이 내년 실제 구매를 예측하는 데 도움이 되는가."),
            ("질문 2", "구매의향 한 문항만으로 충분한가. 아니면 차종 관심과 고객 특성을 함께 봐야 하는가."),
            ("질문 3", "이 결과를 보고서에 그치지 않고 비즈니스 활용과 공개 데이터 자산으로 확장할 수 있는가."),
        ],
        "footer": "연구의 목적: 미래 시점에서 유지되는 예측력 확인",
    },
    {
        "kind": "two",
        "title": "연구목적: 예측",
        "left_title": "설명 중심 접근",
        "left_body": "구매의향과 실제 구매가 관련이 있는지를 해석",
        "right_title": "예측 중심 접근",
        "right_body": "올해 응답만으로 내년 행동을 얼마나 맞힐 수 있는지 검증",
        "footer": [
            "2019년부터 2022년까지의 자료로 모델을 학습했습니다.",
            "2023년 자료로 모델을 조정했고, 2024년 자료로 최종 성능을 확인했습니다.",
        ],
    },
    {
        "kind": "stats",
        "title": "자료구성",
        "stats": [("124,211", "2개년 이상 응답자"), ("57,622", "최종 linked respondents"), ("2019-2024", "공개용 분석 연도")],
        "footer": [
            "동일 응답자를 연도별로 연결할 수 있는 반복조사 자료 사용",
            "현재 연도와 다음 연도가 모두 관측된 respondent-year만 분석에 포함",
            "현재 응답과 1년 후 실제 행동을 직접 연결하는 구조",
        ],
    },
    {
        "kind": "two",
        "title": "방법론 1. 분석표본",
        "left_title": "표본 선택",
        "left_body": "현재 연도와 다음 연도가 모두 존재하는 경우만 남김.\n유효한 구매의향 응답이 있는 행만 사용",
        "right_title": "분석 단위",
        "right_body": "분석 단위는 respondent-year.\n각 행은 다음 해 결과와 직접 연결",
        "footer": [
            "예측이 가능한 경우만 남겨 설문 응답과 다음 해 행동을 일대일로 연결",
        ],
    },
    {
        "kind": "two",
        "title": "방법론 2. 변수구성",
        "left_title": "목표 변수",
        "left_body": "메인 과제는 다음 해 실제 차량 구매 여부.\n별도 과제로 럭셔리 차량 구매 여부도 예측",
        "right_title": "입력 변수",
        "right_body": "구매의향, 관심 차급·차종, 수입·럭셔리 관심,\n연령, 지역, 소득, 가족 구성, 주거 특성 투입",
        "footer": [
            "의향만이 아니라 무엇을 사고 싶은지와 어떤 고객인지까지 함께 반영",
        ],
    },
    {
        "kind": "three",
        "title": "방법론 3. 검증설계",
        "cards": [
            ("비교 모델", "로지스틱 회귀, LightGBM, CatBoost를 비교했습니다."),
            ("평가 지표", "ROC-AUC, PR-AUC, Brier score, top-decile precision을 함께 확인했습니다."),
            ("검증 방식", "2019-2022 학습, 2023 검증, 2024 테스트의 out-of-time 평가를 적용했습니다."),
        ],
        "footer": "같은 연도 안에서 잘 맞는지 본 것이 아니라 실제 미래 시점에서도 유지되는지 확인",
    },
    {
        "kind": "triple",
        "title": "결과 1. 구매의향의 신호력",
        "cards": [
            ("구매의향 집단", "10.34%", "1년 내 실제 구매전환율", NAVY, WHITE),
            ("비의향 집단", "3.83%", "1년 내 실제 구매전환율", WHITE, INK),
            ("차이", "2.7배", "의향 집단의 상대적 우위", ORANGE, WHITE),
        ],
        "message": "구매의향은 실제 구매 가능성을 보여주는 유의미한 신호. 고급차도 의향군 2.64%, 비의향군 0.65%, 약 4.1배 차이",
    },
    {
        "kind": "compare",
        "title": "결과 2. 정보 확장 효과",
        "rows": [
            ("메인 구매전환", "구매의향만 사용\nROC-AUC 0.573 / PR-AUC 0.112", "의향 + 상세 + 프로필\nROC-AUC 0.647 / PR-AUC 0.158"),
            ("럭셔리 구매전환", "구매의향만 사용\nROC-AUC 0.566 / PR-AUC 0.031", "의향 + 상세 + 프로필\nROC-AUC 0.757 / PR-AUC 0.077"),
        ],
        "message": "구매의향만으로는 부족. 관심 차종 정보와 고객 특성을 결합할 때 예측력이 뚜렷하게 개선",
    },
    {
        "kind": "two",
        "title": "결과 3. 시간 이력의 효과",
        "left_title": "메인 구매전환",
        "left_body": "추가적인 시간 이력 정보의 효과는 제한적",
        "right_title": "럭셔리 구매전환",
        "right_body": "시간 이력은 작지만 일관된 성능 개선을 확인",
        "footer": [
            "희귀하고 선택적인 행동일수록 반복응답 이력이 더 유용하게 작동",
            "데이터를 많이 넣는 것이 항상 답은 아니며 목표 행동의 특성에 따라 가치가 달라짐",
        ],
    },
    {
        "kind": "stats",
        "title": "운영 활용성",
        "stats": [("0.647", "Main ROC-AUC"), ("0.789", "Luxury ROC-AUC"), ("0.085 / 0.025", "Platt 보정 후 Brier")],
        "footer": [
            "상위 10% 고득점군만 선별해도 메인 precision은 약 19.8%, 럭셔리는 약 10.1% 수준",
            "특히 럭셔리 과제는 전체 평균 대비 훨씬 높은 밀도로 실제 구매자를 선별 가능",
        ],
    },
    {
        "kind": "three",
        "title": "비즈니스 활용",
        "cards": [
            ("고객 우선순위화", "다음 해 구매 가능성이 높은 고객군을 우선 선별해 캠페인과 세일즈 자원을 더 효율적으로 배분할 수 있습니다."),
            ("럭셔리 잠재고객 탐지", "희귀하지만 가치가 큰 고급차 전환 가능 고객을 조기에 식별해 프리미엄 세그먼트 전략에 활용할 수 있습니다."),
            ("조사 상품 고도화", "설명형 리포트를 넘어 점수형·세그먼트형 데이터 상품으로 확장할 수 있습니다."),
        ],
        "footer": "조사 데이터를 설명형 보고서에서 실행형 비즈니스 자산으로 확장 가능",
    },
    {
        "kind": "stats",
        "title": "공개 데이터셋",
        "stats": [("study_id", "원 IDX를 제거하고 새 익명 ID 부여"), ("20 columns", "연결 분석에 필요한 최소 변수만 유지"), ("102,265 rows", "1년 linked 설계를 유지한 공개용 데이터")],
        "footer": [
            "논문의 핵심 분석 구조를 재현할 수 있는 최소 linked dataset 구성",
            "비식별화와 재사용 가능성을 함께 고려한 public-use 버전",
        ],
    },
    {
        "kind": "two",
        "title": "데이터 페이퍼 확장",
        "left_title": "데이터셋의 가치",
        "left_body": "반복조사 기반 자동차 구매전환 데이터를 재현 가능한 linked 구조로 제공 가능",
        "right_title": "데이터 저널 투고 가치",
        "right_body": "데이터 구조, 비식별화 방식, 활용 가능성을 정리해 독립적인 데이터 페이퍼로 확장 가능",
        "footer": [
            "논문, 발표, 공개용 데이터셋, 데이터 페이퍼까지 이어지는 하나의 패키지로 발전 가능",
        ],
    },
    {
        "kind": "closing",
        "title": "결론",
        "message": "구매의향만으로는 부족.\n그러나 관심 차종, 고객 특성, 엄격한 시간 검증을 결합하면\n설문 데이터는 실제 비즈니스 의사결정에 쓰일 수 있는 예측 자산이 됨",
        "pills": ["논문 결과", "방법론 검증", "비즈니스 활용", "공개용 데이터셋", "데이터 페이퍼"],
    },
]


def txt(slide, x, y, w, h, text, size=20, color=INK, bold=False, font="Malgun Gothic", align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    lines = str(text).split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return box


def shape_card(slide, x, y, w, h, fill=WHITE, line=LINE):
    s = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.color.rgb = line
    s.line.width = Pt(1.25)
    return s


def base(prs, title, band_text=""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = CREAM
    top = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.RECTANGLE, 0, 0, Inches(13.333), Inches(0.58))
    top.fill.solid()
    top.fill.fore_color.rgb = NAVY
    top.line.fill.background()
    if band_text:
        txt(slide, 0.62, 0.13, 4.8, 0.16, band_text, size=10, color=GOLD, bold=True)
    txt(slide, 0.65, 0.88, 11.7, 0.45, title, size=26, color=INK, bold=True, font="Malgun Gothic")
    return slide


def footer(slide, idx):
    txt(slide, 12.05, 7.0, 0.3, 0.16, str(idx), size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def draw_stat_row(slide, stats, y, dark=False):
    fills = [NAVY, NAVY2, ORANGE] if dark else [WHITE, WHITE, WHITE]
    line_colors = fills if dark else [LINE, LINE, LINE]
    value_colors = [WHITE, WHITE, WHITE] if dark else [NAVY, NAVY, NAVY]
    label_colors = [WHITE, WHITE, WHITE] if dark else [MUTED, MUTED, MUTED]
    for i, (value, label) in enumerate(stats):
        x = 0.65 + i * 4.03
        shape_card(slide, x, y, 3.7, 1.75, fill=fills[i], line=line_colors[i])
        txt(slide, x + 0.28, y + 0.38, 3.0, 0.28, value, size=23, color=value_colors[i], bold=True, font="Bahnschrift")
        txt(slide, x + 0.28, y + 1.0, 3.0, 0.24, label, size=11, color=label_colors[i])


def build_cover(prs, idx, spec):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = CREAM
    hero = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.45), Inches(0.25), Inches(12.4), Inches(1.92))
    hero.fill.solid()
    hero.fill.fore_color.rgb = NAVY
    hero.line.fill.background()
    txt(slide, 0.68, 0.52, 4.0, 0.14, "PREDICTIVE SURVEY RESEARCH", size=9, color=GOLD, bold=True)
    txt(slide, 0.68, 0.84, 10.8, 0.55, spec["title"], size=26, color=WHITE, bold=True, font="Malgun Gothic")
    txt(slide, 0.68, 1.5, 9.8, 0.18, spec["subtitle"], size=12, color=WHITE)
    draw_stat_row(slide, spec["stats"], 2.55)
    shape_card(slide, 0.65, 4.35, 12.0, 1.15, fill=WHITE)
    txt(slide, 0.92, 4.68, 10.9, 0.34, spec["message"], size=15, color=INK, bold=True)
    footer(slide, idx)


def build_three(prs, idx, spec):
    slide = base(prs, spec["title"], band_text="KEY MESSAGE")
    for i, (title, body) in enumerate(spec["cards"]):
        x = 0.58 + i * 4.1
        shape_card(slide, x, 1.85, 3.72, 3.05, fill=WHITE)
        txt(slide, x + 0.28, 2.12, 2.9, 0.2, title, size=13, color=NAVY2, bold=True)
        txt(slide, x + 0.28, 2.88, 2.95, 1.15, body, size=16, color=INK, bold=True)
    shape_card(slide, 0.58, 5.35, 12.02, 0.72, fill=SOFT)
    txt(slide, 0.86, 5.58, 11.0, 0.18, spec["footer"], size=13, color=MUTED, bold=True)
    footer(slide, idx)


def build_four(prs, idx, spec):
    slide = base(prs, spec["title"], band_text="METHODOLOGY")
    positions = [(0.58, 1.75), (6.58, 1.75), (0.58, 4.0), (6.58, 4.0)]
    for (x, y), (title, body) in zip(positions, spec["cards"]):
        shape_card(slide, x, y, 5.6, 1.82, fill=WHITE)
        txt(slide, x + 0.28, y + 0.22, 4.8, 0.18, title, size=13, color=NAVY2, bold=True)
        txt(slide, x + 0.28, y + 0.6, 4.9, 0.72, body, size=14, color=INK, bold=True)
    shape_card(slide, 0.58, 6.0, 12.02, 0.64, fill=SOFT)
    txt(slide, 0.86, 6.21, 11.1, 0.16, spec["footer"], size=12, color=INK, bold=True)
    footer(slide, idx)


def build_two(prs, idx, spec):
    slide = base(prs, spec["title"], band_text="COMPARISON")
    shape_card(slide, 0.65, 1.9, 5.75, 2.55, fill=WHITE)
    shape_card(slide, 6.9, 1.9, 5.75, 2.55, fill=RGBColor(255, 235, 223), line=RGBColor(244, 205, 180))
    txt(slide, 0.98, 2.2, 2.5, 0.2, spec["left_title"], size=19, color=NAVY, bold=True)
    txt(slide, 0.98, 2.92, 4.5, 0.82, spec["left_body"], size=20, color=INK, bold=True)
    txt(slide, 7.23, 2.2, 2.5, 0.2, spec["right_title"], size=19, color=ORANGE, bold=True)
    txt(slide, 7.23, 2.92, 4.5, 0.82, spec["right_body"], size=20, color=INK, bold=True)
    shape_card(slide, 0.65, 4.88, 12.0, 1.08, fill=WHITE)
    for i, line in enumerate(spec["footer"]):
        txt(slide, 0.95, 5.15 + i * 0.28, 11.0, 0.16, f"• {line}", size=14, color=INK)
    footer(slide, idx)


def build_stats(prs, idx, spec):
    slide = base(prs, spec["title"], band_text="DATA SNAPSHOT")
    draw_stat_row(slide, spec["stats"], 1.8, dark=True)
    shape_card(slide, 0.65, 4.05, 12.0, 1.72, fill=WHITE)
    for i, line in enumerate(spec["footer"]):
        txt(slide, 0.95, 4.34 + i * 0.36, 11.0, 0.18, f"• {line}", size=15, color=INK)
    footer(slide, idx)


def build_triple(prs, idx, spec):
    slide = base(prs, spec["title"], band_text="RESULT")
    for i, (title, value, note, fill, value_color) in enumerate(spec["cards"]):
        x = 0.65 + i * 4.0
        line = fill if fill != WHITE else LINE
        shape_card(slide, x, 1.95, 3.68, 2.3, fill=fill, line=line)
        title_color = WHITE if fill != WHITE else MUTED
        note_color = WHITE if fill != WHITE else MUTED
        txt(slide, x + 0.26, 2.18, 2.8, 0.16, title, size=11, color=title_color, bold=True)
        txt(slide, x + 0.26, 2.62, 2.8, 0.34, value, size=30, color=value_color, bold=True, font="Bahnschrift")
        txt(slide, x + 0.26, 3.45, 3.0, 0.16, note, size=11, color=note_color)
    shape_card(slide, 0.65, 4.72, 12.0, 0.92, fill=WHITE)
    txt(slide, 0.9, 5.02, 11.0, 0.22, spec["message"], size=14, color=INK, bold=True)
    footer(slide, idx)


def build_compare(prs, idx, spec):
    slide = base(prs, spec["title"], band_text="MODEL COMPARISON")
    for i, (title, left, right) in enumerate(spec["rows"]):
        y = 1.75 + i * 2.05
        shape_card(slide, 0.65, y, 4.9, 1.65, fill=WHITE)
        txt(slide, 0.95, y + 0.2, 3.0, 0.18, title, size=13, color=NAVY2, bold=True)
        txt(slide, 0.95, y + 0.62, 3.7, 0.65, left, size=15, color=INK, bold=True)
        txt(slide, 5.72, y + 0.58, 0.55, 0.2, "→", size=24, color=ORANGE, bold=True, align=PP_ALIGN.CENTER)
        shape_card(slide, 6.35, y, 6.3, 1.65, fill=NAVY, line=NAVY)
        txt(slide, 6.68, y + 0.2, 3.4, 0.18, title, size=13, color=GOLD, bold=True)
        txt(slide, 6.68, y + 0.62, 5.0, 0.65, right, size=15, color=WHITE, bold=True)
    shape_card(slide, 0.65, 5.95, 12.0, 0.78, fill=WHITE)
    txt(slide, 0.9, 6.2, 11.0, 0.18, spec["message"], size=13, color=INK, bold=True)
    footer(slide, idx)


def build_closing(prs, idx, spec):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = CREAM
    panel = slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(0.78), Inches(12.2), Inches(2.45))
    panel.fill.solid()
    panel.fill.fore_color.rgb = NAVY
    panel.line.fill.background()
    txt(slide, 0.88, 1.15, 4.0, 0.16, "FINAL MESSAGE", size=10, color=GOLD, bold=True)
    txt(slide, 0.88, 1.58, 10.6, 1.0, spec["message"], size=22, color=WHITE, bold=True)
    x = 0.82
    for pill in spec["pills"]:
        w = 0.75 + len(pill) * 0.12
        shape_card(slide, x, 4.2, w, 0.62, fill=WHITE)
        txt(slide, x + 0.18, 4.39, w - 0.25, 0.14, pill, size=11, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        x += w + 0.16
    footer(slide, idx)


def build() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    for idx, spec in enumerate(SLIDES, start=1):
        kind = spec["kind"]
        if kind == "cover":
            build_cover(prs, idx, spec)
        elif kind == "three":
            build_three(prs, idx, spec)
        elif kind == "two":
            build_two(prs, idx, spec)
        elif kind == "stats":
            build_stats(prs, idx, spec)
        elif kind == "four":
            build_four(prs, idx, spec)
        elif kind == "triple":
            build_triple(prs, idx, spec)
        elif kind == "compare":
            build_compare(prs, idx, spec)
        elif kind == "closing":
            build_closing(prs, idx, spec)
        else:
            raise ValueError(kind)
    prs.save(OUTPUT_PPTX)
    return OUTPUT_PPTX


if __name__ == "__main__":
    print(build())
