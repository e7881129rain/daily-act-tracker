import datetime as dt
import tempfile
import unittest
from pathlib import Path

import tracker


class TestTracker(unittest.TestCase):
    def test_log_and_update_and_custom_metric(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "habits.csv"
            rc = tracker.main(["-f", str(csv_path), "log", "-d", "2026-12-09", "sleep=7.5", "exercise=30"])
            self.assertEqual(rc, 0)
            self.assertTrue(csv_path.exists())

            # Update same date with custom metric
            rc = tracker.main(["-f", str(csv_path), "log", "-d", "2026-12-09", "meditate=15", "-n", "good day"])
            self.assertEqual(rc, 0)

            fieldnames, rows = tracker.load_rows(csv_path)
            self.assertIn("meditate", fieldnames)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["sleep"], "7.5")
            self.assertEqual(rows[0]["exercise"], "30")
            self.assertEqual(rows[0]["meditate"], "15")
            self.assertEqual(rows[0]["note"], "good day")

    def test_streaks(self):
        rows_by_date = {
            dt.date(2026, 12, 1): {"exercise": "20"},
            dt.date(2026, 12, 2): {"exercise": "30"},
            dt.date(2026, 12, 3): {"exercise": "0"},
            dt.date(2026, 12, 8): {"exercise": "25"},
            dt.date(2026, 12, 9): {"exercise": "40"},
            dt.date(2026, 12, 10): {"exercise": "15"},
        }
        cur, longest = tracker.calc_streaks(rows_by_date, "exercise", dt.date(2026, 12, 10))
        self.assertEqual(cur, 3)
        self.assertEqual(longest, 3)

    def test_sparkline(self):
        s = tracker.sparkline([1.0, 5.0, None, 10.0])
        self.assertEqual(len(s), 4)
        self.assertEqual(s[2], "·")
        self.assertEqual(s[0], "▁")
        self.assertEqual(s[3], "█")

    def test_report_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "habits.csv"
            tracker.main(["-f", str(csv_path), "log", "-d", "2026-12-09", "sleep=7", "read=20"])
            tracker.main(["-f", str(csv_path), "log", "-d", "2026-12-10", "sleep=8", "read=30"])
            rc = tracker.main(["-f", str(csv_path), "report", "-n", "7", "--end-date", "2026-12-10"])
            self.assertEqual(rc, 0)
            rc_list = tracker.main(["-f", str(csv_path), "list", "-n", "5"])
            self.assertEqual(rc_list, 0)

    def test_import_strategies(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "habits.csv"
            src_path = Path(tmp) / "ext.csv"
            tracker.main(["-f", str(csv_path), "log", "-d", "2026-12-09", "sleep=7"])

            src_path.write_text(
                "date,sleep,exercise,meditate\n"
                "2026-12-09,8,30,10\n"
                "2026-12-10,6.5,20,15\n",
                encoding="utf-8",
            )
            rc = tracker.main(["-f", str(csv_path), "import", str(src_path), "--strategy", "fill"])
            self.assertEqual(rc, 0)
            _, rows = tracker.load_rows(csv_path)
            self.assertEqual(len(rows), 2)
            # fill keeps existing sleep=7 on 2026-12-09, but fills exercise=30 and meditate=10
            self.assertEqual(rows[0]["sleep"], "7")
            self.assertEqual(rows[0]["exercise"], "30")
            self.assertEqual(rows[0]["meditate"], "10")


if __name__ == "__main__":
    unittest.main()
