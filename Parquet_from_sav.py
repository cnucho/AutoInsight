# SPSS .sav -> Parquet + stats:varinfo-v1(JSON)
# 요구 패키지: pyreadstat, pandas, pyarrow
# (필요 시) pip로 설치 시도
try:
    import pyreadstat, pandas as pd, pyarrow as pa  # noqa
except Exception as e:
    import sys, subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "pyreadstat", "pandas", "pyarrow"])
    import pyreadstat, pandas as pd, pyarrow as pa  # noqa

import json, math
from pathlib import Path

def _is_probable_id(series: pd.Series) -> bool:
    """모든 값 비결측 & 거의 전부 유일 → ID로 추정"""
    s = series.dropna()
    if len(s) == 0:
        return False
    uniq_ratio = s.nunique() / len(series)
    nonnull_ratio = s.notna().mean()
    return (nonnull_ratio > 0.98) and (uniq_ratio > 0.95)

def _sp_ss_measure_to_schema(measure_value) -> str:
    """
    pyreadstat 메타의 측정수준을 schema 표기로 변환
    - 보통 'scale'|'ordinal'|'nominal' 문자열 또는 코드값이 올 수 있어 대비
    """
    if measure_value is None:
        return "nominal"
    v = str(measure_value).strip().lower()
    if "scale" in v or v == "interval" or v == "ratio":
        return "scale"
    if "ordinal" in v:
        return "ordinal"
    return "nominal"

def _safe_float(x):
    try:
        if x is None:
            return None
        if isinstance(x, (int, float)):
            if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
                return None
            return float(x)
        # 숫자형 문자열도 처리
        return float(str(x))
    except Exception:
        return None

def build_varinfo_json(df: pd.DataFrame, meta, source_file: str) -> dict:
    # 메타에서 필요한 사전들 안전 접근
    # 변수 라벨
    name_to_label = {}
    if getattr(meta, "column_names_to_labels", None):
        name_to_label = dict(meta.column_names_to_labels)

    # 값 라벨
    # pyreadstat: meta.variable_value_labels 또는 meta.value_labels (버전별 다름)
    var_value_labels = {}
    if getattr(meta, "variable_value_labels", None):
        var_value_labels = dict(meta.variable_value_labels)
    elif getattr(meta, "value_labels", None):
        # value_labels는 {labelset_name: {value: label}} 구조일 수 있어 변수 매핑 필요
        # 변수->라벨셋 매핑이 있는 경우 variable_to_labelsets 사용
        if getattr(meta, "variable_to_labelset", None):
            v2l = dict(meta.variable_to_labelset)
            vls = dict(meta.value_labels)
            for var, lsname in v2l.items():
                var_value_labels[var] = vls.get(lsname, {})
        else:
            # 매핑이 없으면 전역 하나만 있다고 가정하고 모두 동일 라벨셋 적용(보수적)
            vls = dict(meta.value_labels)
            if len(vls) == 1:
                only_map = list(vls.values())[0]
                for var in df.columns:
                    var_value_labels[var] = only_map

    # 측정수준
    var_measure = {}
    if getattr(meta, "variable_measure", None):
        var_measure = dict(meta.variable_measure)
    elif getattr(meta, "variable_to_measure", None):
        var_measure = dict(meta.variable_to_measure)

    # 형식/폭/소수점
    var_formats = {}
    if getattr(meta, "variable_formats", None):
        var_formats = dict(meta.variable_formats)
    elif getattr(meta, "formats", None):
        var_formats = dict(meta.formats)

    # 누락값: 변수별 사용자 누락값/구간
    # pyreadstat: variable_to_missing_ranges / variable_to_missing_values (버전 따라 다름)
    var_missing_ranges = {}
    var_missing_values = {}
    if getattr(meta, "variable_to_missing_ranges", None):
        var_missing_ranges = dict(meta.variable_to_missing_ranges)
    if getattr(meta, "variable_to_missing_values", None):
        var_missing_values = dict(meta.variable_to_missing_values)

    # 가중치 변수
    weight_var = None
    if getattr(meta, "weight_variable", None):
        weight_var = meta.weight_variable
    elif getattr(meta, "weight_var_name", None):
        weight_var = meta.weight_var_name

    variables = []
    for col in df.columns:
        s = df[col]
        label = name_to_label.get(col, "")
        measure = _sp_ss_measure_to_schema(var_measure.get(col))
        fmt = var_formats.get(col, None)

        # 폭/소수점 추출(F8.2 같은 표기)
        width = None
        decimals = None
        if isinstance(fmt, str):
            # 포맷 예: F8.2, A20 등
            import re
            m = re.match(r".*?(\d+)(?:\.(\d+))?$", fmt.strip())
            if m:
                width = int(m.group(1))
                if m.group(2):
                    decimals = int(m.group(2))

        # 누락값 정리
        missing_obj = None
        mv = var_missing_values.get(col)
        mr = var_missing_ranges.get(col)
        if mv and len(mv) > 0:
            # 명시적 셋
            missing_obj = {"type": "set", "values": [(_safe_float(v) if isinstance(v, (int, float, str)) else None) for v in mv]}
        elif mr and len(mr) > 0:
            # 구간(여러 구간 중 하나만 예시로 넣지 말고 모두 담자)
            ranges = []
            for lo, hi in mr:
                ranges.append([_safe_float(lo), _safe_float(hi)])
            missing_obj = {"type": "range", "ranges": ranges}

        # 값라벨
        vlabels = []
        vl_map = var_value_labels.get(col, {})
        # 키가 문자열/숫자가 섞일 수 있으므로 그대로 보존
        for val, lab in vl_map.items():
            v = _safe_float(val)
            # 숫자로 변환이 안 되면 원문을 value로 둠
            if v is None and val is not None:
                try:
                    v = int(val)
                except Exception:
                    v = val
            vlabels.append({"value": v, "label": str(lab)})

        # 역할 추정: weight / id / input
        role = "input"
        if weight_var and col == weight_var:
            role = "weight"
        elif _is_probable_id(s):
            role = "id"

        variables.append({
            "name": col,
            "label": label,
            "measure": measure,        # scale|ordinal|nominal
            "role": role,              # input|target|id|weight|null
            "format": fmt,
            "width": width,
            "decimals": decimals,
            "missing": missing_obj,
            "value_labels": vlabels
        })

    return {
        "schema": "stats:varinfo-v1",
        "source": {"file": Path(source_file).name},
        "variables": variables
    }

def convert_sav_to_parquet_and_varinfo(
    sav_path: str,
    parquet_path: str = None,
    varinfo_json_path: str = None,
    parquet_engine: str = "pyarrow",
    compression: str = "snappy"
) -> dict:
    sav_path = Path(sav_path)
    if parquet_path is None:
        parquet_path = sav_path.with_suffix(".parquet")
    if varinfo_json_path is None:
        varinfo_json_path = sav_path.with_suffix(".varinfo.json")

    # 1) .sav 읽기 (데이터 + 메타)
    df, meta = pyreadstat.read_sav(str(sav_path), apply_value_formats=False)  # 원시값 유지
    # 2) Parquet 저장
    df.to_parquet(parquet_path, engine=parquet_engine, compression=compression, index=False)

    # 3) varinfo(JSON) 생성 및 저장
    varinfo = build_varinfo_json(df, meta, source_file=str(sav_path))
    with open(varinfo_json_path, "w", encoding="utf-8") as f:
        json.dump(varinfo, f, ensure_ascii=False, indent=2)

    return {
        "parquet": str(Path(parquet_path).resolve()),
        "varinfo_json": str(Path(varinfo_json_path).resolve()),
        "rows": int(len(df)),
        "cols": int(df.shape[1])
    }

# ==== 사용 예시 ====
# Windows 경로는 raw string(r"...") 또는 슬래시("/") 형태 권장
import sys

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python Parquet_from_sav.py 파일이름.sav")
        sys.exit(1)

    sav_file = sys.argv[1]

    out = convert_sav_to_parquet_and_varinfo(
        sav_path=sav_file,
        parquet_path=None,
        varinfo_json_path=None,
        compression="snappy"
    )

    print(json.dumps(out, ensure_ascii=False, indent=2))