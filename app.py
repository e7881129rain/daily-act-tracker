"""Streamlit dashboard for Daily Act Tracker."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Dict, List

import pandas as pd
import streamlit as st

import tracker

st.set_page_config(page_title="Daily Act Tracker", page_icon="📊", layout="wide")

STRATEGY_MAP = {
    "覆蓋舊資料": "overwrite",
    "保留舊資料（跳過）": "skip",
    "僅填補空白欄位": "fill",
}


def normalize_date(val: object) -> str:
    """Normalize a date value into YYYY-MM-DD, or return empty string if invalid."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    text = str(val).strip()
    if not text:
        return ""
    try:
        return dt.date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.isna(parsed):
            return ""
        return parsed.date().isoformat()


def main() -> None:
    st.title("📊 Daily Act Tracker")
    st.caption("輕量級個人作息、體能與日常習慣追蹤器（純文字 CSV）")

    with st.sidebar:
        st.header("資料檔設定")
        default_path = str(tracker.get_data_path(None))
        csv_files = sorted(p.name for p in Path(".").glob("*.csv"))
        if default_path not in csv_files:
            csv_files.insert(0, default_path)
        file_options = csv_files + ["(自訂 / 新增檔案)"]
        selected_file = st.selectbox("選擇追蹤本 CSV", options=file_options, index=0)
        if selected_file == "(自訂 / 新增檔案)":
            custom_name = st.text_input("輸入檔案路徑", value=default_path)
            data_path = Path(custom_name.strip() or default_path)
        else:
            data_path = Path(selected_file)
        tracker.ensure_csv(data_path, tracker.DEFAULT_METRICS)
        st.info(f"目前使用：`{data_path}`")

    fieldnames, rows = tracker.load_rows(data_path)
    metrics = [c for c in fieldnames if c not in ("date", "note")]

    with st.sidebar:
        st.header("🧩 欄位管理")
        new_col = st.text_input("新增指標欄位", placeholder="例如 meditate")
        if st.button("新增欄位") and new_col.strip():
            col_name = new_col.strip()
            if col_name in fieldnames:
                st.warning(f"欄位 `{col_name}` 已存在")
            else:
                if "note" in fieldnames:
                    fieldnames.insert(fieldnames.index("note"), col_name)
                else:
                    fieldnames.append(col_name)
                tracker.save_rows(data_path, fieldnames, rows)
                st.success(f"已新增欄位 `{col_name}`")
                st.rerun()

        if metrics:
            del_col = st.selectbox("刪除指標欄位", options=["(選擇欄位)"] + metrics)
            if del_col != "(選擇欄位)" and st.button("確認刪除欄位"):
                new_fields = [c for c in fieldnames if c != del_col]
                new_rows = [{k: v for k, v in r.items() if k != del_col} for r in rows]
                tracker.save_rows(data_path, new_fields, new_rows)
                st.success(f"已刪除欄位 `{del_col}`")
                st.rerun()

    with st.sidebar:
        st.header("🎯 每日目標設定")
        goals: Dict[str, float] = {}
        for m in metrics:
            g_val = st.number_input(
                f"{m} 目標（0 表示不設）",
                min_value=0.0,
                value=0.0,
                step=1.0,
                key=f"goal_{m}",
            )
            if g_val > 0:
                goals[m] = g_val

    tab_import, tab_log, tab_report = st.tabs(
        ["📥 匯入 CSV", "✍️ 新增 / 更新紀錄", "📈 紀錄與趨勢報表"]
    )

    with tab_import:
        st.subheader("匯入外部 CSV")
        uploaded = st.file_uploader("選擇或拖曳 CSV 檔案", type=["csv"])
        if uploaded is not None:
            try:
                raw_df = pd.read_csv(uploaded, dtype=str).fillna("")
            except Exception as exc:
                st.error(f"無法讀取 CSV：{exc}")
                raw_df = None

            if raw_df is not None:
                st.write(f"共讀取 **{len(raw_df)}** 筆資料，欄位：{list(raw_df.columns)}")
                st.dataframe(raw_df.head(10), use_container_width=True)

                st.markdown("#### 1. 欄位對應")
                target_options = ["(略過)", "date", "note"] + metrics + ["(保留為自訂欄位)"]
                col_map: Dict[str, str] = {}
                cols_ui = st.columns(min(3, max(1, len(raw_df.columns))))
                for idx, src_col in enumerate(raw_df.columns):
                    lower_src = src_col.strip().lower()
                    if lower_src in target_options:
                        default_idx = target_options.index(lower_src)
                    elif lower_src in ("日期", "day"):
                        default_idx = target_options.index("date")
                    elif lower_src in ("備註", "notes"):
                        default_idx = target_options.index("note")
                    else:
                        default_idx = target_options.index("(保留為自訂欄位)")

                    with cols_ui[idx % len(cols_ui)]:
                        choice = st.selectbox(
                            f"來源欄位：`{src_col}`",
                            options=target_options,
                            index=default_idx,
                            key=f"map_{src_col}",
                        )
                        col_map[src_col] = choice

                st.markdown("#### 2. 日期衝突處理")
                strategy_label = st.radio(
                    "當匯入的日期已存在於目前資料檔時：",
                    options=list(STRATEGY_MAP.keys()),
                    horizontal=True,
                )

                if st.button("確認匯入", type="primary"):
                    if "date" not in col_map.values():
                        st.error("請至少將一個來源欄位對應到 `date`。")
                    else:
                        incoming: List[Dict[str, str]] = []
                        for _, r in raw_df.iterrows():
                            item: Dict[str, str] = {}
                            for src_col, target in col_map.items():
                                if target == "(略過)":
                                    continue
                                val = str(r[src_col]).strip()
                                if target == "date":
                                    item["date"] = normalize_date(val)
                                elif target == "(保留為自訂欄位)":
                                    item[src_col.strip()] = val
                                else:
                                    item[target] = val
                            incoming.append(item)

                        new_fields, new_rows, stats = tracker.merge_rows(
                            fieldnames, rows, incoming, strategy=STRATEGY_MAP[strategy_label]
                        )
                        tracker.save_rows(data_path, new_fields, new_rows)
                        st.success(
                            f"匯入完成！新增 {stats['inserted']} 筆、更新 {stats['updated']} 筆、略過 {stats['skipped']} 筆。"
                        )
                        st.rerun()

    with tab_log:
        st.subheader("手動新增或更新紀錄")
        with st.form("log_form"):
            log_date = st.date_input("日期", value=dt.date.today())
            metric_vals: Dict[str, str] = {}
            m_cols = st.columns(min(4, max(1, len(metrics))))
            for idx, m in enumerate(metrics):
                with m_cols[idx % len(m_cols)]:
                    metric_vals[m] = st.text_input(m, value="", placeholder="留空表示不更新")
            note_val = st.text_input("note（備註）", value="")
            submitted = st.form_submit_button("儲存紀錄", type="primary")

            if submitted:
                d_str = log_date.isoformat()
                row_data: Dict[str, str] = {"date": d_str}
                for m, v in metric_vals.items():
                    if v.strip():
                        row_data[m] = v.strip()
                if note_val.strip():
                    row_data["note"] = note_val.strip()

                new_fields, new_rows, _ = tracker.merge_rows(
                    fieldnames, rows, [row_data], strategy="overwrite"
                )
                tracker.save_rows(data_path, new_fields, new_rows)
                st.success(f"已儲存 {d_str} 的紀錄！")
                st.rerun()

    with tab_report:
        st.subheader("紀錄列表與趨勢")
        if not rows:
            st.info("目前尚無紀錄，請先匯入 CSV 或手動新增。")
        else:
            df = pd.DataFrame(rows)
            days = st.slider("顯示最近天數", min_value=7, max_value=90, value=14)
            recent_df = df.tail(days).copy()

            # 1. Streak & Summary Metrics + Goal Achievement
            if metrics:
                rows_by_date = {r["date"]: r for r in rows if r.get("date")}
                end_date = dt.date.today()
                stat_cols = st.columns(min(4, len(metrics)))
                for idx, m in enumerate(metrics):
                    vals = pd.to_numeric(recent_df[m], errors="coerce").dropna()
                    avg_txt = f"{vals.mean():.1f}" if not vals.empty else "-"
                    cur_s, max_s = tracker.calc_streaks(rows_by_date, m, end_date)
                    delta_txt = f"連續 {cur_s} 天（最長 {max_s} 天）"
                    if m in goals and not vals.empty:
                        hit_rate = (vals >= goals[m]).mean() * 100
                        delta_txt += f" · 達標 {hit_rate:.0f}%"
                    with stat_cols[idx % len(stat_cols)]:
                        st.metric(label=f"{m}（平均）", value=avg_txt, delta=delta_txt)

                # 本週 vs 上週對比（最近 7 天 vs 前 7 天）
                st.markdown("#### 本週 vs 上週對比（近 7 天平均）")
                today = dt.date.today()
                this_week_dates = {(today - dt.timedelta(days=i)).isoformat() for i in range(7)}
                prev_week_dates = {(today - dt.timedelta(days=i)).isoformat() for i in range(7, 14)}
                wow_cols = st.columns(min(4, len(metrics)))
                for idx, m in enumerate(metrics):
                    cur_vals = [
                        v for d in this_week_dates
                        if d in rows_by_date and (v := tracker.parse_float(rows_by_date[d].get(m, ""))) is not None
                    ]
                    prev_vals = [
                        v for d in prev_week_dates
                        if d in rows_by_date and (v := tracker.parse_float(rows_by_date[d].get(m, ""))) is not None
                    ]
                    cur_avg = sum(cur_vals) / len(cur_vals) if cur_vals else None
                    prev_avg = sum(prev_vals) / len(prev_vals) if prev_vals else None
                    val_str = f"{cur_avg:.1f}" if cur_avg is not None else "-"
                    diff_str = (
                        f"{cur_avg - prev_avg:+.1f} vs 上週"
                        if (cur_avg is not None and prev_avg is not None)
                        else "無上週對比資料"
                    )
                    with wow_cols[idx % len(wow_cols)]:
                        st.metric(label=f"{m}（本週）", value=val_str, delta=diff_str)

                chart_df = recent_df.set_index("date")[metrics].apply(
                    pd.to_numeric, errors="coerce"
                )
                st.line_chart(chart_df)

            # 2. Inline Edit & Delete
            st.markdown("#### 編輯或刪除紀錄")
            st.caption("可直接雙擊儲存格修改內容，或勾選左側核取方塊後按 Delete 刪除列，完成後點擊「儲存表格變更」。")
            edited_df = st.data_editor(
                recent_df.iloc[::-1],
                use_container_width=True,
                hide_index=True,
                num_rows="dynamic",
                key="records_editor",
            )
            if st.button("儲存表格變更"):
                edited_dates = set(recent_df["date"].tolist())
                kept_rows = [r for r in rows if r.get("date") not in edited_dates]
                updated_rows = (
                    edited_df.fillna("")
                    .astype(str)
                    .to_dict(orient="records")
                )
                valid_updated = [r for r in updated_rows if r.get("date", "").strip()]
                tracker.save_rows(data_path, fieldnames, kept_rows + valid_updated)
                st.success("已儲存表格變更！")
                st.rerun()

            # 3. Export / Backup
            st.markdown("#### 匯出與備份")
            exp_col1, exp_col2 = st.columns(2)
            with exp_col1:
                st.download_button(
                    label="下載完整 CSV",
                    data=df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=data_path.name,
                    mime="text/csv",
                )
            with exp_col2:
                st.download_button(
                    label=f"下載最近 {days} 天 CSV",
                    data=recent_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"recent_{days}d_{data_path.name}",
                    mime="text/csv",
                )


if __name__ == "__main__":
    main()
