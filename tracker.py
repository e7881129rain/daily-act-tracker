#!/usr/bin/env python3
"""
Daily Act Tracker - 輕量級個人作息、體能與日常習慣 CLI 追蹤器
使用純文字 CSV 儲存，零外部依賴，支援快速紀錄、每週平均、連續天數與趨勢圖。
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DEFAULT_FILE = "habits.csv"
DEFAULT_METRICS = ["sleep", "exercise", "read", "focus"]
SPARK_CHARS = "▁▂▃▄▅▆▇█"


def get_data_path(file_arg: Optional[str]) -> Path:
    if file_arg:
        return Path(file_arg)
    env_file = os.environ.get("TRACKER_FILE")
    if env_file:
        return Path(env_file)
    return Path(DEFAULT_FILE)


def ensure_csv(path: Path, metrics: List[str]) -> List[str]:
    """Ensure CSV exists; return header metric columns (excluding date and note)."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = ["date"] + metrics + ["note"]
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
        return metrics

    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            fieldnames = ["date"] + metrics + ["note"]
            with path.open("w", newline="", encoding="utf-8") as wf:
                writer = csv.DictWriter(wf, fieldnames=fieldnames)
                writer.writeheader()
            return metrics
        return [col for col in header if col not in ("date", "note")]


def load_rows(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    if not path.exists():
        return ["date"] + DEFAULT_METRICS + ["note"], []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or (["date"] + DEFAULT_METRICS + ["note"]))
        rows = list(reader)
    rows.sort(key=lambda r: r.get("date", ""))
    return fieldnames, rows


def save_rows(path: Path, fieldnames: List[str], rows: List[Dict[str, str]]) -> None:
    rows.sort(key=lambda r: r.get("date", ""))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def parse_float(val: str) -> Optional[float]:
    val = val.strip()
    if not val:
        return None
    try:
        return float(val)
    except ValueError:
        return None


def sparkline(values: List[Optional[float]]) -> str:
    nums = [v for v in values if v is not None]
    if not nums:
        return "·" * len(values)
    lo, hi = min(nums), max(nums)
    out = []
    for v in values:
        if v is None:
            out.append("·")
        elif hi == lo:
            out.append(SPARK_CHARS[3] if v > 0 else SPARK_CHARS[0])
        else:
            idx = int((v - lo) / (hi - lo) * (len(SPARK_CHARS) - 1))
            out.append(SPARK_CHARS[idx])
    return "".join(out)


def calc_streaks(rows_by_date: Dict[dt.date, Dict[str, str]], metric: str, ref_date: dt.date) -> Tuple[int, int]:
    """Return (current_streak, longest_streak) where metric > 0 counts as active."""
    if not rows_by_date:
        return 0, 0

    active_dates = {
        d for d, r in rows_by_date.items()
        if (val := parse_float(r.get(metric, ""))) is not None and val > 0
    }
    if not active_dates:
        return 0, 0

    cur = 0
    d = ref_date
    while d in active_dates:
        cur += 1
        d -= dt.timedelta(days=1)

    sorted_dates = sorted(active_dates)
    longest = 1
    run = 1
    for prev, curr in zip(sorted_dates, sorted_dates[1:]):
        if (curr - prev).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1
    return cur, longest


def cmd_log(args: argparse.Namespace) -> int:
    path = get_data_path(args.file)
    target_date = args.date or dt.date.today().isoformat()
    try:
        dt.date.fromisoformat(target_date)
    except ValueError:
        print(f"錯誤：日期格式需為 YYYY-MM-DD（收到：{target_date}）", file=sys.stderr)
        return 1

    updates: Dict[str, str] = {}
    for item in args.items:
        if "=" not in item:
            print(f"錯誤：格式需為 key=value（收到：{item}）", file=sys.stderr)
            return 1
        k, v = item.split("=", 1)
        k = k.strip()
        if not k or k in ("date", "note"):
            print(f"錯誤：無效的欄位名稱：{k}", file=sys.stderr)
            return 1
        updates[k] = v.strip()

    if args.note is not None:
        updates["note"] = args.note

    ensure_csv(path, DEFAULT_METRICS)
    fieldnames, rows = load_rows(path)
    metrics = [c for c in fieldnames if c not in ("date", "note")]

    for k in updates:
        if k not in ("date", "note") and k not in metrics:
            metrics.append(k)
            fieldnames = ["date"] + metrics + ["note"]

    if args.interactive or not updates:
        print(f"紀錄日期：{target_date}（直接按 Enter 跳過）")
        for m in metrics:
            val = input(f"  {m}: ").strip()
            if val:
                updates[m] = val
        note_val = input("  note (備註): ").strip()
        if note_val:
            updates["note"] = note_val

    existing = next((r for r in rows if r.get("date") == target_date), None)
    if existing is not None:
        existing.update(updates)
        action = "已更新"
    else:
        new_row = {"date": target_date}
        new_row.update(updates)
        rows.append(new_row)
        action = "已新增"

    save_rows(path, fieldnames, rows)
    print(f"{action} {target_date} 的紀錄 -> {path}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    path = get_data_path(args.file)
    if not path.exists():
        print(f"找不到資料檔：{path}。請先使用 `log` 新增紀錄。")
        return 0

    fieldnames, rows = load_rows(path)
    recent = rows[-args.days :] if args.days > 0 else rows
    if not recent:
        print("目前沒有任何紀錄。")
        return 0

    widths = {col: max(len(col), *(len(r.get(col, "")) for r in recent)) for col in fieldnames}
    header_line = " | ".join(col.ljust(widths[col]) for col in fieldnames)
    sep_line = "-+-".join("-" * widths[col] for col in fieldnames)
    print(header_line)
    print(sep_line)
    for r in recent:
        print(" | ".join(r.get(col, "").ljust(widths[col]) for col in fieldnames))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    path = get_data_path(args.file)
    if not path.exists():
        print(f"找不到資料檔：{path}。請先使用 `log` 新增紀錄。")
        return 0

    fieldnames, rows = load_rows(path)
    metrics = [col for col in fieldnames if col not in ("date", "note")]
    if not rows:
        print("目前沒有任何紀錄。")
        return 0

    rows_by_date: Dict[dt.date, Dict[str, str]] = {}
    for r in rows:
        try:
            d = dt.date.fromisoformat(r["date"])
            rows_by_date[d] = r
        except (KeyError, ValueError):
            continue

    end_date = dt.date.fromisoformat(args.end_date) if args.end_date else dt.date.today()
    days = args.days
    start_date = end_date - dt.timedelta(days=days - 1)
    date_range = [start_date + dt.timedelta(days=i) for i in range(days)]

    print(f"=== 習慣追蹤報表 ({start_date.isoformat()} ~ {end_date.isoformat()}，共 {days} 天) ===")
    print(f"資料來源：{path}\n")

    col_w = max(10, *(len(m) for m in metrics))
    print(f"{'項目'.ljust(col_w)} | {'平均':>7} | {'總和':>7} | {'目前連續':>8} | {'最長連續':>8} | 趨勢圖 ({days}d)")
    print("-" * (col_w + 55))

    for m in metrics:
        series: List[Optional[float]] = []
        for d in date_range:
            row = rows_by_date.get(d)
            series.append(parse_float(row.get(m, "")) if row else None)

        valid = [v for v in series if v is not None]
        avg_str = f"{sum(valid) / len(valid):.2f}" if valid else "-"
        sum_str = f"{sum(valid):.1f}" if valid else "-"
        cur_streak, max_streak = calc_streaks(rows_by_date, m, end_date)
        spark = sparkline(series)

        print(
            f"{m.ljust(col_w)} | {avg_str:>7} | {sum_str:>7} | "
            f"{(str(cur_streak) + '天'):>8} | {(str(max_streak) + '天'):>8} | {spark}"
        )

    return 0


def merge_rows(
    existing_fields: List[str],
    existing_rows: List[Dict[str, str]],
    incoming_rows: List[Dict[str, str]],
    strategy: str = "overwrite",
) -> Tuple[List[str], List[Dict[str, str]], Dict[str, int]]:
    """Merge incoming rows into existing rows using strategy: overwrite, skip, or fill."""
    all_fields = list(existing_fields)
    for row in incoming_rows:
        for k in row:
            if k not in all_fields:
                if "note" in all_fields:
                    all_fields.insert(all_fields.index("note"), k)
                else:
                    all_fields.append(k)

    by_date: Dict[str, Dict[str, str]] = {
        r["date"]: dict(r) for r in existing_rows if r.get("date")
    }
    stats = {"inserted": 0, "updated": 0, "skipped": 0}

    for inc in incoming_rows:
        d = inc.get("date", "").strip()
        if not d:
            stats["skipped"] += 1
            continue
        if d not in by_date:
            by_date[d] = {k: inc.get(k, "") for k in all_fields}
            stats["inserted"] += 1
            continue

        if strategy == "skip":
            stats["skipped"] += 1
        elif strategy == "overwrite":
            merged = dict(by_date[d])
            for k, v in inc.items():
                if v != "":
                    merged[k] = v
            by_date[d] = merged
            stats["updated"] += 1
        else:  # fill
            merged = dict(by_date[d])
            changed = False
            for k, v in inc.items():
                if v != "" and str(merged.get(k, "")).strip() == "":
                    merged[k] = v
                    changed = True
            by_date[d] = merged
            if changed:
                stats["updated"] += 1
            else:
                stats["skipped"] += 1

    return all_fields, list(by_date.values()), stats


def cmd_import(args: argparse.Namespace) -> int:
    src_path = Path(args.source)
    if not src_path.exists():
        print(f"錯誤：找不到來源檔案 {src_path}", file=sys.stderr)
        return 1

    dest_path = get_data_path(args.file)
    ensure_csv(dest_path, DEFAULT_METRICS)
    existing_fields, existing_rows = load_rows(dest_path)

    with src_path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "date" not in reader.fieldnames:
            print("錯誤：來源 CSV 必須包含 date 欄位", file=sys.stderr)
            return 1
        incoming_rows = [{k: (v or "").strip() for k, v in row.items()} for row in reader]

    new_fields, new_rows, stats = merge_rows(
        existing_fields, existing_rows, incoming_rows, strategy=args.strategy
    )
    save_rows(dest_path, new_fields, new_rows)
    print(
        f"匯入完成 -> {dest_path}（新增 {stats['inserted']} 筆、更新 {stats['updated']} 筆、略過 {stats['skipped']} 筆）"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracker.py",
        description="輕量級個人作息、體能與日常習慣 CLI 追蹤器（純文字 CSV）",
    )
    parser.add_argument("-f", "--file", help=f"指定 CSV 檔案路徑（預設：{DEFAULT_FILE} 或環境變數 TRACKER_FILE）")

    sub = parser.add_subparsers(dest="command", required=True)

    p_log = sub.add_parser("log", help="新增或更新單日紀錄")
    p_log.add_argument("items", nargs="*", help="欄位值，格式為 key=value，例如 sleep=7.5 exercise=30")
    p_log.add_argument("-d", "--date", help="指定日期 YYYY-MM-DD（預設為今天）")
    p_log.add_argument("-n", "--note", help="當日備註")
    p_log.add_argument("-i", "--interactive", action="store_true", help="互動式逐欄輸入")
    p_log.set_defaults(func=cmd_log)

    p_list = sub.add_parser("list", help="顯示最近幾天的原始紀錄")
    p_list.add_argument("-n", "--days", type=int, default=7, help="顯示最近幾筆（預設 7，0 表示全部）")
    p_list.set_defaults(func=cmd_list)

    p_report = sub.add_parser("report", help="產生週報／區間統計、連續天數與趨勢圖")
    p_report.add_argument("-n", "--days", type=int, default=7, help="統計天數（預設 7 天）")
    p_report.add_argument("--end-date", help="結束日期 YYYY-MM-DD（預設為今天）")
    p_report.set_defaults(func=cmd_report)

    p_import = sub.add_parser("import", help="從外部 CSV 匯入並合併紀錄")
    p_import.add_argument("source", help="來源 CSV 檔案路徑（需包含 date 欄位）")
    p_import.add_argument(
        "--strategy",
        choices=["overwrite", "skip", "fill"],
        default="overwrite",
        help="日期衝突處理方式：overwrite（覆蓋，預設）、skip（略過）、fill（僅填補空白）",
    )
    p_import.set_defaults(func=cmd_import)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
