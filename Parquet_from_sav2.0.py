# Parquet_from_sav2_1.py

import os
import sys
import pandas as pd
import pyreadstat
import pyarrow as pa
import pyarrow.parquet as pq


def build_varinfo_from_meta(meta):
    varinfo = []

    col_names = getattr(meta, "column_names", []) or []
    col_labels = getattr(meta, "column_labels", []) or []

    label_map = {}
    for i, name in enumerate(col_names):
        label_map[name] = col_labels[i] if i < len(col_labels) else ""

    original_types = getattr(meta, "original_variable_types", {}) or {}
    value_labels = getattr(meta, "variable_value_labels", {}) or {}

    for name in col_names:
        varinfo.append({
            "var_name": name,
            "label": label_map.get(name, ""),
            "type": str(original_types.get(name, "")),
            "value_labels": str(value_labels.get(name, {}))
        })

    return pd.DataFrame(varinfo)


def convert_sav_to_parquet_and_varinfo(
    sav_path,
    out_parquet=None,
    chunksize=2000,
    compression="snappy"
):
    if out_parquet is None:
        out_parquet = os.path.splitext(sav_path)[0] + ".parquet"

    print(f"[START] {sav_path}")

    # 1) 메타데이터만 먼저 읽기
    _, meta = pyreadstat.read_sav(
        sav_path,
        metadataonly=True
    )

    total_rows = getattr(meta, "number_rows", None)
    if total_rows is None:
        raise RuntimeError("행 수(number_rows)를 메타데이터에서 읽지 못했다.")

    print(f"[META] rows={total_rows}, cols={len(meta.column_names)}")

    writer = None
    processed = 0

    # 2) row_offset / row_limit 수동 분할 읽기
    for offset in range(0, total_rows, chunksize):
        limit = min(chunksize, total_rows - offset)
        print(f"[READ] offset={offset}, limit={limit}")

        df, _ = pyreadstat.read_sav(
            sav_path,
            row_offset=offset,
            row_limit=limit,
            apply_value_formats=False,
            disable_datetime_conversion=True
        )

        # 메모리 더 줄이고 싶으면 여기서 object 컬럼 정리 가능
        # 예: 긴 문자열이 많으면 필요 시 astype("string")/category 처리

        table = pa.Table.from_pandas(df, preserve_index=False)

        if writer is None:
            writer = pq.ParquetWriter(
                out_parquet,
                table.schema,
                compression=compression
            )

        writer.write_table(table)
        processed += len(df)

        del df
        del table

    if writer is not None:
        writer.close()

    print(f"[DONE] rows={processed} -> {out_parquet}")

    varinfo_df = build_varinfo_from_meta(meta)

    return {
        "parquet_path": out_parquet,
        "varinfo": varinfo_df
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python Parquet_from_sav2_1.py 파일.sav")
        sys.exit(1)

    sav_file = sys.argv[1]

    result = convert_sav_to_parquet_and_varinfo(
        sav_file,
        chunksize=2000   # 처음엔 작게 시작
    )

    varinfo_path = os.path.splitext(sav_file)[0] + "_varinfo.csv"
    result["varinfo"].to_csv(varinfo_path, index=False, encoding="utf-8-sig")

    print(f"[VARINFO SAVED] {varinfo_path}")