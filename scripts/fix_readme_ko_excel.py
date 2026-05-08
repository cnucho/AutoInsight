from __future__ import annotations

from pathlib import Path

import pandas as pd


ROWS = [
    {"구분": "워크북", "항목": "파일명", "설명": "purchase_intention_conversion_tables_fixed_ko.xlsx"},
    {"구분": "워크북", "항목": "목적", "설명": "일반차 및 고급차의 연도별 구매의향 수준과 의향-실구매 전환 추세를 표로 정리한 워크북"},
    {"구분": "워크북", "항목": "원천 파일", "설명": "auto.csv"},
    {"구분": "워크북", "항목": "의향 표의 단위", "설명": "해당 연도 응답자 행 (same-year respondent rows)"},
    {"구분": "워크북", "항목": "전환 표의 단위", "설명": "같은 IDX의 t년 응답과 t+1년 결과를 연결한 링크 응답자-연도 행 (linked respondent-year rows)"},
    {"구분": "워크북", "항목": "링크의 의미", "설명": "같은 IDX가 연속 연도에 존재하고, 해당 분석에 필요한 다음 해 결과변수가 관측되는 경우"},
    {"구분": "워크북", "항목": "원천 데이터 연도", "설명": "2019-2025"},
    {"구분": "워크북", "항목": "의향 표 연도 범위", "설명": "2019-2025"},
    {"구분": "워크북", "항목": "전환 표 결과연도 범위", "설명": "2020-2025 (2019-2024 응답을 다음 해 결과와 연결하여 생성)"},
    {"구분": "원 변수", "항목": "Q1901", "설명": "당해연도 구매의향 문항. 본 워크북에서는 1=새 차를 살 것이다, 2=새 차와 중고차를 모두 고려, 3=중고차를 살 것이다로 사용"},
    {"구분": "원 변수", "항목": "Q190210", "설명": "당해연도 구입계획 1위의 수입차 Public/Luxury 파생변수. 코드 2=Luxury"},
    {"구분": "원 변수", "항목": "Q191110", "설명": "당해연도 구입계획 2위의 수입차 Public/Luxury 파생변수. 코드 2=Luxury"},
    {"구분": "원 변수", "항목": "B", "설명": "다음해 실제 새차 구매 여부. 본 워크북에서는 1=구매, 3=비구매로 사용"},
    {"구분": "원 변수", "항목": "Q01010110", "설명": "다음해 실제 주사용차의 Public/Luxury 구분. 코드 2=Luxury"},
    {"구분": "원 변수", "항목": "DEMO02", "설명": "당해연도 연령대"},
    {"구분": "원 변수", "항목": "DEMO08", "설명": "당해연도 가구소득 구간"},
    {"구분": "원 변수", "항목": "DEMO09", "설명": "당해연도 거주지역"},
    {"구분": "원 변수", "항목": "Q190202", "설명": "당해연도 구입계획 1위 차급"},
    {"구분": "파생 변수", "항목": "intend_new", "설명": "Q1901이 1 또는 2이면 1, 아니면 0. 일반차 구매의향 지표"},
    {"구분": "파생 변수", "항목": "intend_luxury", "설명": "Q190210=2 또는 Q191110=2이면 1, 아니면 0. 고급차 구매의향 지표"},
    {"구분": "파생 변수", "항목": "y_general", "설명": "다음해 B=1이면 1, 아니면 0. 일반차 실제구매 결과"},
    {"구분": "파생 변수", "항목": "y_luxury", "설명": "다음해 B=1 이고 다음해 Q01010110=2이면 1, 아니면 0. 고급차 실제구매 결과"},
    {"구분": "파생 변수", "항목": "luxury_observed", "설명": "다음해 Q01010110이 Public 또는 Luxury로 관측된 경우 1. 고급차 전환표 작성에 필요"},
    {"구분": "시트 설명", "항목": "intent_year", "설명": "2019-2025 전체 응답자 기준 연도별 의향률 표. 분모는 해당 연도 전체 응답자 수"},
    {"구분": "칼럼 설명", "항목": "intent_year.year", "설명": "응답연도"},
    {"구분": "칼럼 설명", "항목": "intent_year.n_total", "설명": "해당 연도 전체 응답자 수. 의향률 분모"},
    {"구분": "칼럼 설명", "항목": "intent_year.n_new_intenders", "설명": "Q1901 in {1,2}인 응답자 수. new_intention_rate의 분자"},
    {"구분": "칼럼 설명", "항목": "intent_year.n_luxury_intenders", "설명": "Q190210=2 또는 Q191110=2인 응답자 수. luxury_intention_rate의 분자"},
    {"구분": "칼럼 설명", "항목": "intent_year.new_intention_rate", "설명": "n_new_intenders / n_total"},
    {"구분": "칼럼 설명", "항목": "intent_year.luxury_intention_rate", "설명": "n_luxury_intenders / n_total"},
    {"구분": "시트 설명", "항목": "intent_age", "설명": "2019-2025 연령대별 의향률 표. DEMO02가 있는 응답자만 포함"},
    {"구분": "칼럼 설명", "항목": "intent_age.age_group", "설명": "DEMO02를 20대, 30대, 40대, 50대, 60대이상으로 변환한 값"},
    {"구분": "시트 설명", "항목": "intent_region", "설명": "2019-2025 지역별 의향률 표. DEMO09가 있는 응답자만 포함"},
    {"구분": "칼럼 설명", "항목": "intent_region.region_group", "설명": "DEMO09 지역 라벨"},
    {"구분": "시트 설명", "항목": "intent_income", "설명": "2019-2025 소득별 의향률 표. DEMO08이 있는 응답자만 포함"},
    {"구분": "칼럼 설명", "항목": "intent_income.income_group", "설명": "DEMO08 소득구간 라벨"},
    {"구분": "시트 설명", "항목": "intent_class", "설명": "2019-2025 차급별 의향률 표. Q190202가 있고 기타/미정(97/98)이 아닌 경우만 포함"},
    {"구분": "칼럼 설명", "항목": "intent_class.class_group", "설명": "Q190202 차급 라벨"},
    {"구분": "시트 설명", "항목": "conv_year", "설명": "2020-2025 결과연도 기준 의향-실구매 전환표. 일반차와 고급차를 task로 구분"},
    {"구분": "칼럼 설명", "항목": "conv_year.task", "설명": "general=일반차, luxury=고급차"},
    {"구분": "칼럼 설명", "항목": "conv_year.purchase_year", "설명": "실제 구매 결과가 관측되는 연도 (t+1)"},
    {"구분": "칼럼 설명", "항목": "conv_year.segment", "설명": "이 시트에서는 항상 all"},
    {"구분": "칼럼 설명", "항목": "conv_year.n_intenders", "설명": "task별 의향자 수. general은 intend_new=1, luxury는 intend_luxury=1인 링크표본 수"},
    {"구분": "칼럼 설명", "항목": "conv_year.n_non_intenders", "설명": "task별 비의향자 수. general은 intend_new=0, luxury는 intend_luxury=0인 링크표본 수"},
    {"구분": "칼럼 설명", "항목": "conv_year.buyers_from_intenders", "설명": "의향자 중 실제 구매자 수"},
    {"구분": "칼럼 설명", "항목": "conv_year.buyers_from_non_intenders", "설명": "비의향자 중 실제 구매자 수"},
    {"구분": "칼럼 설명", "항목": "conv_year.buyers_total", "설명": "실제 구매자 전체 수 = buyers_from_intenders + buyers_from_non_intenders"},
    {"구분": "칼럼 설명", "항목": "conv_year.conversion_rate_intenders", "설명": "buyers_from_intenders / n_intenders"},
    {"구분": "칼럼 설명", "항목": "conv_year.conversion_rate_non_intenders", "설명": "buyers_from_non_intenders / n_non_intenders"},
    {"구분": "칼럼 설명", "항목": "conv_year.purchase_share_from_intenders", "설명": "buyers_from_intenders / buyers_total"},
    {"구분": "칼럼 설명", "항목": "conv_year.purchase_share_from_non_intenders", "설명": "buyers_from_non_intenders / buyers_total"},
    {"구분": "칼럼 설명", "항목": "conv_year.lift_of_intention", "설명": "conversion_rate_intenders / conversion_rate_non_intenders. 비의향자 전환율이 0이면 공란"},
    {"구분": "칼럼 설명", "항목": "conv_year.intent_definition", "설명": "task별 의향 정의 문장"},
    {"구분": "칼럼 설명", "항목": "conv_year.purchase_definition", "설명": "task별 실제구매 정의 문장"},
    {"구분": "시트 설명", "항목": "conv_age", "설명": "2020-2025 결과연도 기준 연령대별 전환표. conv_year와 같은 칼럼을 age_group별로 계산"},
    {"구분": "시트 설명", "항목": "conv_region", "설명": "2020-2025 결과연도 기준 지역별 전환표. conv_year와 같은 칼럼을 region_group별로 계산"},
    {"구분": "시트 설명", "항목": "conv_income", "설명": "2020-2025 결과연도 기준 소득별 전환표. conv_year와 같은 칼럼을 income_group별로 계산"},
    {"구분": "시트 설명", "항목": "conv_class", "설명": "2020-2025 결과연도 기준 차급별 전환표. Q190202가 있고 기타/미정(97/98)이 아닌 경우만 포함"},
    {"구분": "주의", "항목": "의향률과 전환율의 분모 차이", "설명": "의향률은 당해연도 전체 응답자를 분모로 하고, 전환율은 다음해 결과 확인이 가능한 링크표본을 분모로 함"},
    {"구분": "주의", "항목": "고급차 전환표 모집단", "설명": "고급차 전환은 다음해 Q01010110이 관측된 경우만 포함하므로 일반차 전환표와 표본 수가 다를 수 있음"},
]


def main() -> None:
    source_path = Path("parsed_output/report_tables/purchase_intention_conversion_tables_fixed.xlsx")
    target_path = Path("parsed_output/report_tables/purchase_intention_conversion_tables_fixed_ko.xlsx")
    if not source_path.exists():
        raise FileNotFoundError(source_path)

    readme_ko = pd.DataFrame(ROWS)
    xls = pd.ExcelFile(source_path)
    with pd.ExcelWriter(target_path, engine="openpyxl") as writer:
        for sheet_name in xls.sheet_names:
            if sheet_name == "README_KO":
                continue
            pd.read_excel(source_path, sheet_name=sheet_name).to_excel(writer, sheet_name=sheet_name, index=False)
        readme_ko.to_excel(writer, sheet_name="README_KO", index=False)

    md_path = Path("parsed_output/report_tables/README_KO_fixed.md")
    lines = ["# 구매의향-전환 표 설명", ""]
    for row in ROWS:
        lines.append(f"- {row['구분']} | {row['항목']}: {row['설명']}")
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print(target_path.resolve())
    print(md_path.resolve())
    print(readme_ko.head(5).to_dict(orient="records"))


if __name__ == "__main__":
    main()
