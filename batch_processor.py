"""
Batch Review Processor for TextMood.
Processes CSV and TXT review datasets, aggregates statistics, and exports results.
"""

import csv
import os
import re
from collections import Counter
from aspect_analyzer import ReviewDiagnosticsEngine
from mood_engine import build_overview_speech


class BatchReviewProcessor:
    def __init__(self, engine=None):
        self.engine = engine or ReviewDiagnosticsEngine()

    def process_file(self, filepath, text_column=None, progress_callback=None):
        """
        Reads and analyzes a CSV or TXT file.
        Returns:
            - summary: dict with overall aggregate statistics
            - rows: list of dicts with per-row results
            - columns: list of detected header columns
            - detected_col: name of the column used for review text
        """
        ext = os.path.splitext(filepath)[1].lower()
        if ext == ".txt":
            return self._process_txt(filepath, progress_callback)
        else:
            return self._process_csv(filepath, text_column, progress_callback)

    def _process_txt(self, filepath, progress_callback):
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            lines = [line.strip() for line in f if line.strip()]

        total = len(lines)
        results = []
        for idx, line in enumerate(lines):
            res = self.engine.analyze_review(line)
            if res:
                res["original_text"] = line
                res["row_id"] = idx + 1
                results.append(res)
            if progress_callback and total > 0:
                progress_callback(int((idx + 1) / total * 100))

        summary = self._aggregate_results(results)
        return summary, results, ["Review"], "Review"

    def _process_csv(self, filepath, text_column=None, progress_callback=None):
        with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample)
                # A one-column CSV can make the sniffer pick a letter as delimiter.
                if dialect.delimiter not in (",", ";", "\t", "|"):
                    dialect = csv.excel
            except Exception:
                dialect = csv.excel

            reader = csv.DictReader(f, dialect=dialect)
            columns = reader.fieldnames or []
            rows = list(reader)

        if not columns or not rows:
            raise ValueError("The selected CSV file is empty or could not be parsed.")

        # Auto-detect review text column if not specified
        if not text_column or text_column not in columns:
            text_column = self._detect_text_column(columns, rows)

        total = len(rows)
        results = []
        for idx, row in enumerate(rows):
            val = row.get(text_column)
            raw_text = (val if isinstance(val, str) else ("" if val is None else str(val))).strip()
            if raw_text:
                res = self.engine.analyze_review(raw_text)
                if res:
                    res["row_id"] = idx + 1
                    res["original_row"] = row
                    res["original_text"] = raw_text
                    results.append(res)
            if progress_callback and total > 0:
                progress_callback(int((idx + 1) / total * 100))

        summary = self._aggregate_results(results)
        return summary, results, columns, text_column

    def _detect_text_column(self, columns, rows):
        """Auto-detects which column contains review/feedback text."""
        candidates = ["review", "reviews", "comment", "comments", "text", "feedback",
                      "content", "body", "message", "description", "summary", "opinion"]
        col_lower_map = {c.lower().strip(): c for c in columns}

        for cand in candidates:
            if cand in col_lower_map:
                return col_lower_map[cand]

        # Fallback: check average string length of each column across first 10 rows
        best_col = columns[0]
        max_len = 0
        sample_rows = rows[:10]
        for col in columns:
            total_len = sum(len(str(r.get(col) or "")) for r in sample_rows)
            avg_len = total_len / max(1, len(sample_rows))
            if avg_len > max_len:
                max_len = avg_len
                best_col = col

        return best_col

    def _aggregate_results(self, results):
        """Aggregates metrics and top likes/dislikes across all processed reviews."""
        total = len(results)
        if total == 0:
            return {
                "total": 0, "positive_pct": 0, "mixed_pct": 0, "negative_pct": 0,
                "neutral_pct": 0, "unsupported_pct": 0,
                "avg_score": 0.0, "top_likes": [], "top_dislikes": [], "top_neutrals": [],
                "action_plan": [], "overview_speech": "There are no entries to summarize yet."
            }

        pos_count = sum(1 for r in results if r["verdict_badge"] == "POSITIVE")
        neg_count = sum(1 for r in results if r["verdict_badge"] == "NEGATIVE")
        mix_count = sum(1 for r in results if r["verdict_badge"] == "MIXED")
        neu_count = sum(1 for r in results if r["verdict_badge"] == "NEUTRAL")
        uns_count = sum(1 for r in results if r["verdict_badge"] == "UNSUPPORTED")

        avg_score = sum(r["overall_compound"] for r in results) / total

        likes_counter = Counter()
        dislikes_counter = Counter()
        neutrals_counter = Counter()

        for r in results:
            for l in r.get("likes", []):
                likes_counter[l["aspect"]] += 1
            for d in r.get("dislikes", []):
                dislikes_counter[d["aspect"]] += 1
            for n in r.get("neutrals", []):
                neutrals_counter[n["aspect"]] += 1

        top_likes = likes_counter.most_common(5)
        top_dislikes = dislikes_counter.most_common(5)
        top_neutrals = neutrals_counter.most_common(5)
        improvement_summary = self._build_improvement_summary(
            top_dislikes, top_neutrals, top_likes, uns_count)
        overview_speech = build_overview_speech(
            total, pos_count, mix_count, neu_count, neg_count, uns_count,
            top_likes, top_dislikes, top_neutrals,
            improvement_summary=improvement_summary, noun="reviews")

        # Generate Master Action Plan
        action_plan = []
        if top_dislikes:
            names = [f"{aspect} ({count} complaints)" for aspect, count in top_dislikes[:2]]
            action_plan.append({
                "tag": "Urgent Fix",
                "color": "#ef4444",
                "text": f"Critical pain points: {', '.join(names)}. Resolve in next release to cut returns."
            })

        if top_neutrals:
            names = [f"{aspect} ({count} mentions)" for aspect, count in top_neutrals[:2]]
            action_plan.append({
                "tag": "Optimization",
                "color": "#f59e0b",
                "text": f"Room to elevate: {', '.join(names)}. Refine specs to upgrade 3-star ratings to 5 stars."
            })

        if top_likes:
            names = [f"{aspect} ({count} praise)" for aspect, count in top_likes[:2]]
            action_plan.append({
                "tag": "Marketing",
                "color": "#10b981",
                "text": f"Top selling points: {', '.join(names)}. Highlight as headlines in advertising."
            })

        return {
            "total": total,
            "positive_count": pos_count,
            "positive_pct": round(pos_count / total * 100, 1),
            "mixed_count": mix_count,
            "mixed_pct": round(mix_count / total * 100, 1),
            "negative_count": neg_count,
            "negative_pct": round(neg_count / total * 100, 1),
            "neutral_count": neu_count,
            "neutral_pct": round(neu_count / total * 100, 1),
            "unsupported_count": uns_count,
            "unsupported_pct": round(uns_count / total * 100, 1),
            "top_likes": top_likes,
            "top_dislikes": top_dislikes,
            "top_neutrals": top_neutrals,
            "action_plan": action_plan,
            "improvement_summary": improvement_summary,
            "overview_speech": overview_speech,
        }

    # ----------------------------------------------------------
    # Batch verdict speech (what can be improved across all reviews)
    # ----------------------------------------------------------
    SPEECH_NAMES = {
        "Sound & Audio": "sound quality", "Screen & Display": "screen",
        "Color & Look": "color", "Design & Aesthetics": "design",
        "Fabric & Texture": "fabric", "Sizing & Fit": "fit",
        "Weight & Portability": "weight", "Shipping & Delivery": "delivery",
        "Smell & Odor": "smell", "Taste & Flavor": "taste", "Food Quality": "food",
        "Coffee Quality": "coffee", "Case & Cover": "cover", "Room & Comfort": "room",
        "Breakfast & Food": "breakfast", "Staff & Service": "staff",
        "Price & Value": "price", "Overall Quality": "overall quality",
    }

    @classmethod
    def _speech_name(cls, name):
        if name in cls.SPEECH_NAMES:
            return cls.SPEECH_NAMES[name]
        return " ".join(w if (len(w) > 1 and w.isupper()) else w.lower()
                        for w in str(name).split(" "))

    @classmethod
    def _join_speech(cls, names):
        names = [cls._speech_name(n) for n in names]
        if not names:
            return ""
        if len(names) == 1:
            return names[0]
        if len(names) == 2:
            return f"{names[0]} and {names[1]}"
        return ", ".join(names[:-1]) + " and " + names[-1]

    def _build_improvement_summary(self, top_dislikes, top_neutrals, top_likes, uns_count):
        sentences = []
        if top_dislikes:
            counted = []
            for aspect, count in top_dislikes[:3]:
                word = "mention" if count == 1 else "mentions"
                counted.append(f"{self._speech_name(aspect)} ({count} {word})")
            if len(counted) == 1:
                problems = counted[0]
            else:
                problems = ", ".join(counted[:-1]) + " and " + counted[-1]
            sentences.append(f"Across all reviews, the main problems are {problems}.")
            fix = self._join_speech([a for a, _ in top_dislikes[:3]])
            sentences.append(f"To improve, focus on the {fix} first.")
            if top_neutrals:
                nt = [a for a, _ in top_neutrals[:2]]
                watch = self._join_speech(nt)
                verb = "are" if len(nt) > 1 else "is"
                sentences.append(
                    f"The {watch} {verb} also mentioned without a clear feeling, so it is worth a closer look.")
        elif top_likes:
            sentences.append("No clear complaints appear in this batch. The reviews are mostly positive.")
            best = self._join_speech([a for a, _ in top_likes[:3]])
            sentences.append(f"The top strong points are the {best}.")
            keep = self._join_speech([a for a, _ in top_likes[:2]])
            sentences.append(f"To keep customers happy, keep highlighting the {keep}.")
            if top_neutrals:
                nt = [a for a, _ in top_neutrals[:2]]
                watch = self._join_speech(nt)
                verb = "are" if len(nt) > 1 else "is"
                sentences.append(
                    f"The {watch} {verb} mentioned without a clear feeling. Ask customers for more details about it.")
        else:
            sentences.append("No clear complaints appear in this batch.")
            if top_neutrals:
                nt = [a for a, _ in top_neutrals[:2]]
                watch = self._join_speech(nt)
                verb = "are" if len(nt) > 1 else "is"
                sentences.append(
                    f"The {watch} {verb} mentioned without a clear feeling, so it is worth a closer look.")
            sentences.append("The reviews do not give a clear improvement point.")
        if uns_count:
            if uns_count == 1:
                sentences.append("1 review was not in English and was left out of the improvement list.")
            else:
                sentences.append(
                    f"{uns_count} reviews were not in English and were left out of the improvement list.")
        return " ".join(sentences)

    @staticmethod
    def _split_sentences(text):
        return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]

    def export_csv(self, results, output_filepath):
        """Exports full analyzed results to a new CSV file."""
        if not results:
            return False

        # Gather base keys from original_row if available
        first = results[0]
        base_keys = list(first.get("original_row", {}).keys()) if "original_row" in first else ["Review"]

        fieldnames = base_keys + [
            "TextMood_Verdict", "TextMood_Score", "Certainty", "Verdict_Reason",
            "Customer_Likes", "Customer_Average", "Customer_Dislikes",
            "Action_Recommendation"
        ]

        with open(output_filepath, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for r in results:
                row_data = dict(r.get("original_row", {"Review": r.get("original_text", "")}))
                row_data["TextMood_Verdict"] = r.get("verdict_badge", "")
                row_data["TextMood_Score"] = f"{r.get('overall_compound', 0.0):+.2f}"
                row_data["Certainty"] = r.get("certainty", "") or "—"
                row_data["Verdict_Reason"] = r.get("verdict_reason") or r.get("insight_summary", "")
                row_data["Customer_Likes"] = ", ".join([x["aspect"] for x in r.get("likes", [])])
                row_data["Customer_Average"] = ", ".join([x["aspect"] for x in r.get("neutrals", [])])
                row_data["Customer_Dislikes"] = ", ".join([x["aspect"] for x in r.get("dislikes", [])])
                
                recs = [a["action"] for a in r.get("recommendations", [])]
                row_data["Action_Recommendation"] = " | ".join(recs)

                writer.writerow(row_data)

            # Overall batch summary and what can be improved (below the rows)
            summary = self._aggregate_results(results)
            plain = csv.writer(f)
            plain.writerow([])
            plain.writerow(["BATCH SUMMARY"])
            plain.writerow(["Total Reviews", summary["total"]])
            plain.writerow(["Negative", summary["negative_count"]])
            plain.writerow(["Neutral", summary["neutral_count"]])
            plain.writerow(["Mixed", summary["mixed_count"]])
            plain.writerow(["Positive", summary["positive_count"]])
            if summary.get("unsupported_count"):
                plain.writerow(["Not English", summary["unsupported_count"]])
            plain.writerow([])
            plain.writerow(["BATCH VERDICT SPEECH"])
            for sentence in self._split_sentences(summary.get("overview_speech", "")):
                plain.writerow([sentence])
            plain.writerow([])
            plain.writerow(["WHAT CAN BE IMPROVED"])
            for sentence in self._split_sentences(summary.get("improvement_summary", "")):
                plain.writerow([sentence])

        return True


if __name__ == "__main__":
    processor = BatchReviewProcessor()
    summary, results, cols, text_col = processor.process_file("sample_reviews.csv")
    print("BATCH SUMMARY:")
    print(f"Total: {summary['total']} reviews")
    print(f"Negative: {summary['negative_pct']}%, Neutral: {summary['neutral_pct']}%, "
          f"Mixed: {summary['mixed_pct']}%, Positive: {summary['positive_pct']}%")
    print(f"Top Likes: {summary['top_likes']}")
    print(f"Top Dislikes: {summary['top_dislikes']}")
    print(f"Action Plan: {summary['action_plan']}")

    processor.export_csv(results, "sample_analyzed_output.csv")
    print("Exported sample_analyzed_output.csv successfully!")
