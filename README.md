# Daily Act Tracker（個人作息、體能與日常習慣追蹤器）

輕量級、零外部依賴的 Python CLI 工具，使用純文字 CSV（預設 `habits.csv`）紀錄每日作息與習慣，資料格式完全掌握在自己手裡。

## 特色

- **純文字 CSV 儲存**：預設欄位為 `date, sleep, exercise, read, focus, note`，也可隨時透過 `key=value` 動態新增自訂欄位。
- **快速命令列輸入**：一行指令完成紀錄，或使用 `-i` 互動模式逐欄輸入。
- **輕量週報與趨勢圖**：自動計算區間平均、總和、目前連續天數（Streak）、最長連續天數，以及 Unicode 趨勢圖（`▁▂▃▄▅▆▇█`）。

## 使用方式

### 1. 新增或更新紀錄（`log`）

```bash
# 快速紀錄今天
python tracker.py log sleep=7.5 exercise=30 read=20 focus=2 -n "精神不錯"

# 指定日期補登
python tracker.py log -d 2026-12-09 sleep=6.5 exercise=0 read=15

# 動態新增自訂欄位（例如 meditate）
python tracker.py log meditate=15

# 互動式逐欄輸入
python tracker.py log -i
```

### 2. 查看最近紀錄（`list`）

```bash
# 顯示最近 7 筆（預設）
python tracker.py list

# 顯示全部紀錄
python tracker.py list -n 0
```

### 3. 產生報表與趨勢圖（`report`）

```bash
# 產生最近 7 天報表（預設）
python tracker.py report

# 產生最近 14 天報表
python tracker.py report -n 14
```

### 4. 從外部 CSV 匯入（`import`）

```bash
# 匯入外部 CSV（預設覆蓋同日期舊資料）
python tracker.py import other.csv

# 指定衝突處理策略：overwrite（覆蓋）/ skip（略過）/ fill（僅填補空白）
python tracker.py import other.csv --strategy fill
```

### 指定資料檔路徑

可使用 `-f` / `--file` 或環境變數 `TRACKER_FILE` 指定 CSV 檔案位置：

```bash
python tracker.py -f my_2026.csv report
```

## Streamlit 網頁版面（選用）

若想透過圖形化介面匯入 CSV、手動紀錄或檢視趨勢圖表，可安裝依賴後啟動 Streamlit：

```bash
pip install -r requirements.txt
streamlit run app.py
```

也可以直接雙擊啟動檔：
- **Windows**：`start.bat`
- **macOS**：`start.command`（首次使用需先在終端機執行 `chmod +x start.command`）

網頁版支援：
- **匯入 CSV**：拖曳上傳、互動式欄位對應、自訂欄位保留，以及日期衝突處理（覆蓋 / 跳過 / 僅填補空白）。
- **新增 / 更新紀錄**：表單式輸入每日作息與備註。
- **紀錄與趨勢報表**：顯示各指標平均值、目前／最長連續天數（Streak）、每日目標與達標率、折線圖、表格直接編輯／刪除，以及一鍵下載完整或區間 CSV 備份。
