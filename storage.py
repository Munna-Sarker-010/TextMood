"""
Persistent Database Storage for TextMood.
Uses local SQLite (100% offline, zero setup, single-file).
Manages Reports (Collections) and saved Analysis Entries.
"""

import sqlite3
import os
import sys
import json
import csv
from datetime import datetime


def default_db_path():
    """Permanent location for the database.
    Next to TextMood.exe (frozen app) or next to the script (dev run).
    Falls back to the user's AppData folder if that folder is not writable."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))

    try:
        probe = os.path.join(base, ".textmood_write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return os.path.join(base, "textmood_data.db")
    except OSError:
        pass

    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(appdata, "TextMood")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "textmood_data.db")


class TextMoodDatabase:
    def __init__(self, db_path=None):
        if not db_path:
            db_path = default_db_path()
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                verdict TEXT,
                compound REAL,
                dominant_emotion TEXT,
                theme TEXT,
                insight_summary TEXT,
                liked TEXT DEFAULT '',
                disliked TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (report_id) REFERENCES reports (id) ON DELETE CASCADE
            );
            """)
            conn.commit()

            # Old databases get the two new columns (liked / disliked features)
            cur.execute("PRAGMA table_info(entries);")
            columns = [c[1] for c in cur.fetchall()]
            if "liked" not in columns:
                cur.execute("ALTER TABLE entries ADD COLUMN liked TEXT DEFAULT '';")
            if "disliked" not in columns:
                cur.execute("ALTER TABLE entries ADD COLUMN disliked TEXT DEFAULT '';")
            if "certainty" not in columns:
                cur.execute("ALTER TABLE entries ADD COLUMN certainty TEXT DEFAULT '';")
            conn.commit()

            # Remove the old empty default report. Saved Reports shows only
            # reports that the user creates.
            cur.execute("""
                DELETE FROM reports
                WHERE name = 'General Insights'
                  AND id NOT IN (SELECT DISTINCT report_id FROM entries);
            """)
            conn.commit()

    def get_reports(self):
        """Returns list of all reports with their entry counts."""
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            SELECT r.id, r.name, r.description, r.created_at, COUNT(e.id) as entry_count
            FROM reports r
            LEFT JOIN entries e ON r.id = e.report_id
            GROUP BY r.id
            ORDER BY r.id ASC;
            """)
            rows = cur.fetchall()
            return [
                {"id": r[0], "name": r[1], "description": r[2], "created_at": r[3], "count": r[4]}
                for r in rows
            ]

    def create_report(self, name, description=""):
        name = name.strip()
        if not name:
            raise ValueError("Report name cannot be empty.")
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO reports (name, description) VALUES (?, ?);", (name, description))
            conn.commit()
            return cur.lastrowid

    def delete_report(self, report_id):
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM entries WHERE report_id = ?;", (report_id,))
            cur.execute("DELETE FROM reports WHERE id = ?;", (report_id,))
            conn.commit()
            return True

    def add_entry(self, report_id, analysis_res):
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO entries (report_id, text, verdict, compound, dominant_emotion, theme, insight_summary, liked, disliked, certainty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                report_id,
                analysis_res.get("text", ""),
                analysis_res.get("verdict_badge", "NEUTRAL"),
                analysis_res.get("overall_compound", 0.0),
                analysis_res.get("dominant_emotion", "Neutral"),
                analysis_res.get("theme", "General"),
                analysis_res.get("verdict_reason") or analysis_res.get("insight_summary", ""),
                analysis_res.get("liked", ""),
                analysis_res.get("disliked", ""),
                analysis_res.get("certainty", "")
            ))
            conn.commit()
            return cur.lastrowid

    def get_entries(self, report_id):
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
            SELECT id, text, verdict, compound, dominant_emotion, theme, insight_summary, created_at, liked, disliked, certainty
            FROM entries
            WHERE report_id = ?
            ORDER BY id DESC;
            """, (report_id,))
            rows = cur.fetchall()
            return [
                {
                    "id": r[0], "text": r[1], "verdict": r[2], "compound": r[3],
                    "dominant_emotion": r[4], "theme": r[5], "insight_summary": r[6], "created_at": r[7],
                    "liked": r[8] or "", "disliked": r[9] or "",
                    "certainty": r[10] or ""
                }
                for r in rows
            ]

    def get_report_summary(self, report_id):
        entries = self.get_entries(report_id)
        total = len(entries)
        if total == 0:
            return {
                "total": 0, "pos_count": 0, "mix_count": 0, "neu_count": 0, "neg_count": 0,
                "pos_pct": 0.0, "mix_pct": 0.0, "neu_pct": 0.0, "neg_pct": 0.0,
                "avg_score": 0.0, "emotions": [], "scores": [],
                "top_likes": [], "top_dislikes": [], "top_neutrals": [],
                "overview_speech": "There are no saved entries to summarize yet."
            }

        pos = sum(1 for e in entries if e["verdict"] == "POSITIVE")
        mix = sum(1 for e in entries if e["verdict"] == "MIXED")
        # Entries without a mood result (for example "Language not supported")
        # count as neutral so the split still adds up to 100%.
        neu = sum(1 for e in entries if e["verdict"] in ("NEUTRAL", "UNSUPPORTED", None, ""))
        neg = sum(1 for e in entries if e["verdict"] == "NEGATIVE")
        avg_score = sum(e["compound"] for e in entries) / total

        from collections import Counter
        from mood_engine import build_overview_speech, build_improvement_speech
        emo_counts = Counter(e["dominant_emotion"] for e in entries)

        like_counter, dislike_counter, neutral_counter = Counter(), Counter(), Counter()
        for e in entries:
            for item in (e.get("liked") or "").split(","):
                item = item.strip()
                if item:
                    like_counter[item] += 1
            for item in (e.get("disliked") or "").split(","):
                item = item.strip()
                if item:
                    dislike_counter[item] += 1
        top_likes = like_counter.most_common(5)
        top_dislikes = dislike_counter.most_common(5)
        top_neutrals = neutral_counter.most_common(5)
        overview_speech = build_overview_speech(
            total, pos, mix, neu, neg, 0, top_likes, top_dislikes, top_neutrals,
            improvement_summary=build_improvement_speech(
                top_dislikes, top_neutrals, top_likes, 0, "saved entries", count=total),
            noun="saved entries")

        return {
            "total": total,
            "pos_count": pos,
            "pos_pct": round(pos / total * 100, 1),
            "mix_count": mix,
            "mix_pct": round(mix / total * 100, 1),
            "neu_count": neu,
            "neu_pct": round(neu / total * 100, 1),
            "neg_count": neg,
            "neg_pct": round(neg / total * 100, 1),
            "avg_score": round(avg_score, 2),
            "emotions": emo_counts.most_common(6),
            "scores": [e["compound"] for e in entries],
            "top_likes": top_likes,
            "top_dislikes": top_dislikes,
            "top_neutrals": top_neutrals,
            "overview_speech": overview_speech,
        }

    def export_report_csv(self, report_id, output_path):
        entries = self.get_entries(report_id)
        if not entries:
            return False

        summary = self.get_report_summary(report_id)
        with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["No", "ID", "Date", "Text", "Verdict", "Compound_Score", "Dominant_Emotion", "Theme", "Certainty", "Verdict_Reason", "Liked_Features", "Disliked_Features"])
            for no, e in enumerate(entries, 1):
                writer.writerow([
                    no, e["id"], e["created_at"], e["text"], e["verdict"],
                    f"{e['compound']:+.2f}", e["dominant_emotion"], e["theme"],
                    e.get("certainty", "") or "—", e["insight_summary"],
                    e.get("liked", ""), e.get("disliked", "")
                ])
            writer.writerow([])
            writer.writerow(["REPORT SUMMARY"])
            writer.writerow(["Total Entries", summary["total"]])
            writer.writerow(["Negative", summary["neg_count"]])
            writer.writerow(["Neutral", summary["neu_count"]])
            writer.writerow(["Mixed", summary["mix_count"]])
            writer.writerow(["Positive", summary["pos_count"]])
            writer.writerow([])
            writer.writerow(["REPORT VERDICT SPEECH"])
            import re as _re
            for sentence in [s.strip() for s in _re.split(r"(?<=[.!?])\s+", summary.get("overview_speech", "")) if s.strip()]:
                writer.writerow([sentence])
        return True


if __name__ == "__main__":
    db = TextMoodDatabase()
    reports = db.get_reports()
    print("REPORTS:", reports)
