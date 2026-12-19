"""
TextMood test script (fully offline, no extra tools needed).

Run from the project folder:
    python test_textmood.py            # summary table
    python test_textmood.py --verbose  # every case

It checks:
1. Expected verdict for many product types and moods.
2. Verdict speech rules (overall mood, why, good, bad, improvement).
3. Simple language rules (double negatives, comparisons, all-caps, expectations).
4. Certainty level present and valid.
5. Batch CSV export (Certainty, Verdict_Reason, summary, improvements).
6. Saved report storage (certainty saved and exported).
"""

import csv
import os
import sys
import tempfile

from aspect_analyzer import ReviewDiagnosticsEngine
from batch_processor import BatchReviewProcessor
from storage import TextMoodDatabase

# (category, [(review text, expected verdict), ...])
GROUPS = [
    ("Positive", [
        ("I love this phone. The camera is amazing and the battery lasts all day.", "POSITIVE"),
        ("The biryani was delicious and the portion was big. Highly recommend!", "POSITIVE"),
        ("Best product ever. Works perfectly and the quality is excellent.", "POSITIVE"),
        ("The hotel room was clean and the staff was very friendly.", "POSITIVE"),
        ("The course content is useful and the teacher is helpful.", "POSITIVE"),
        ("The delivery was fast and the packaging was well packed.", "POSITIVE"),
        ("The shampoo made my hair soft and the smell is nice.", "POSITIVE"),
        ("This laptop is fast, light and the screen is bright.", "POSITIVE"),
        ("The movie story was great and the acting was excellent.", "POSITIVE"),
        ("The jacket fits well and the fabric is comfortable.", "POSITIVE"),
        ("The quality is good.", "POSITIVE"),
        ("The chair is comfortable and strong.", "POSITIVE"),
    ]),
    ("Mostly positive", [
        ("The battery is good, the camera is great and the display is nice, but the phone is slow.", "POSITIVE"),
        ("The food was tasty and fresh, but the delivery was late.", "POSITIVE"),
        ("I like everything about this phone, but the battery is bad.", "POSITIVE"),
        ("The refrigerator cools well and the freezer is big, but the price is high.", "POSITIVE"),
        ("The shirt fabric is soft and the color is bright, but the size is too tight.", "POSITIVE"),
        ("The speaker sound is loud and clear and the battery lasts all day, but the price is a bit high.", "POSITIVE"),
        ("The mattress is comfortable and the price is good, but the delivery was late.", "POSITIVE"),
    ]),
    ("Mixed", [
        ("The headphones sound is amazing, but the ear pads are uncomfortable and the battery dies too fast.", "MIXED"),
        ("The battery is good but the camera is terrible.", "MIXED"),
        ("The camera is great, but the battery is bad.", "MIXED"),
        ("The screen is bright and the sound is good, but the battery is weak and the charger is slow.", "MIXED"),
        ("The course content is useful and the teacher is helpful, but the platform is slow and the videos buffer a lot.", "MIXED"),
        ("The phone is fast but the battery drains very fast.", "MIXED"),
        ("The shoes look good but the sole came off.", "MIXED"),
        ("The food was delicious, but the service was slow.", "MIXED"),
        ("The delivery was fast, but the product was damaged.", "MIXED"),
    ]),
    ("Mostly negative", [
        ("The milk was expired and the packet was leaking. Very bad condition.", "NEGATIVE"),
        ("The mobile app crashes every time I open it and the login never works.", "NEGATIVE"),
        ("The delivery was fast, but the box was damaged and the charger was missing.", "NEGATIVE"),
        ("The phone is good, but the battery is terrible and the camera is blurry.", "NEGATIVE"),
        ("The room was clean, but the AC was noisy and the wifi was too slow.", "NEGATIVE"),
        ("The camera is great, but the battery is bad and the screen is damaged.", "NEGATIVE"),
    ]),
    ("Negative", [
        ("This product is terrible and the quality is terrible.", "NEGATIVE"),
        ("Waste of money. Do not buy this product.", "NEGATIVE"),
        ("The phone is slow, the battery dies fast and the screen is blurry.", "NEGATIVE"),
        ("The shirt color is faded and the fabric feels cheap.", "NEGATIVE"),
        ("The service was rude and the food was cold.", "NEGATIVE"),
        ("The room was dirty and the bathroom smelled bad.", "NEGATIVE"),
        ("The sunscreen made my skin itchy and left a white cast.", "NEGATIVE"),
        ("The medicine gave me a headache and made me dizzy.", "NEGATIVE"),
        ("The laptop overheats and the fan is very loud.", "NEGATIVE"),
        ("The product came broken and the seller never replies.", "NEGATIVE"),
        ("The camera is not good.", "NEGATIVE"),
        ("The quality is not as good as expected.", "NEGATIVE"),
        ("The new phone is worse than before.", "NEGATIVE"),
    ]),
    ("Neutral", [
        ("The phone comes with a charger and a case in the box.", "NEUTRAL"),
        ("The product is fine, nothing special.", "NEUTRAL"),
        ("Average product, nothing special.", "NEUTRAL"),
        ("The meeting is at 10 am in room 204.", "NEUTRAL"),
        ("I bought this shirt last week from the store.", "NEUTRAL"),
        ("The order number is 45892 and the package arrived on Monday.", "NEUTRAL"),
    ]),
    ("Not English", [
        ("দারুণ প্রোডাক্ট", "UNSUPPORTED"),
        ("একদম বাজে প্রোডাক্ট", "UNSUPPORTED"),
        ("খাবারটা খুব ভালো ছিল", "UNSUPPORTED"),
    ]),
    ("Language rules", [
        ("The product is not bad at all.", "POSITIVE"),
        ("This product TERRIBLE and the quality is TERRIBLE.", "NEGATIVE"),
        ("The new phone is better than the old one.", "POSITIVE"),
        ("I expected more from this product.", "NEGATIVE"),
        ("The hotel met my expectations.", "POSITIVE"),
        ("The quality is not good.", "NEGATIVE"),
    ]),
]

CERT_LEVELS = ("Low", "Medium", "High", "—")


def check_speech(res, verdict):
    """Return a list of speech problems (empty means good)."""
    problems = []
    speech = res.get("insight_summary") or ""
    if not speech.startswith("The overall mood is"):
        problems.append("speech does not start with the overall mood")
    if not speech.rstrip().endswith("."):
        problems.append("speech does not end with a full stop")
    if "  " in speech or " ," in speech or "the ." in speech:
        problems.append("spacing or grammar problem")
    need_word = {"POSITIVE": "positive", "NEGATIVE": "negative",
                 "MIXED": "mixed", "NEUTRAL": "neutral"}[verdict]
    if need_word not in speech:
        problems.append(f"speech does not say the mood '{need_word}'")
    if verdict == "MIXED":
        if "not happy with" not in speech or ("likes" not in speech and "happy with" not in speech):
            problems.append("mixed speech does not state both sides")
        if "To make it better" not in speech:
            problems.append("mixed speech has no improvement")
    elif verdict == "POSITIVE":
        if "happy with" not in speech:
            problems.append("positive speech does not say what is good")
        if "To make it better" not in speech and "No clear problem" not in speech:
            problems.append("positive speech has no improvement or no-problem line")
    elif verdict == "NEGATIVE":
        if "not happy with" not in speech:
            problems.append("negative speech does not say what is bad")
        if "To make it better" not in speech:
            problems.append("negative speech has no improvement")
    elif verdict == "NEUTRAL":
        if "No clear improvement" not in speech:
            problems.append("neutral speech has no clear closing line")
    return problems


def main():
    verbose = "--verbose" in sys.argv
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    engine = ReviewDiagnosticsEngine()

    total_pass = 0
    total_cases = 0
    summary_rows = []
    extra_fail = []
    cert_seen = set()
    for category, cases in GROUPS:
        passed = 0
        for text, expected in cases:
            total_cases += 1
            res = engine.analyze_review(text)
            got = res.get("verdict_badge")
            cert = res.get("certainty")
            cert_seen.add(cert)
            problems = []
            if got != expected:
                problems.append(f"verdict {got} != {expected}")
            if cert not in CERT_LEVELS:
                problems.append(f"bad certainty {cert!r}")
            if expected == "UNSUPPORTED":
                if cert != "—":
                    problems.append("unsupported certainty should be —")
            else:
                problems.extend(check_speech(res, expected))
            ok = not problems
            passed += ok
            total_pass += ok
            if verbose or not ok:
                short = text if len(text) <= 58 else text[:55] + "..."
                mark = "PASS" if ok else "FAIL"
                line = f"  [{mark}] {category}: {short} -> {got} ({cert})"
                print(line)
                for p in problems:
                    print(f"         - {p}")
                if not ok:
                    print(f"         speech: {res.get('insight_summary')}")
        pct = (passed / len(cases) * 100.0) if cases else 100.0
        summary_rows.append((category, passed, len(cases), pct))

    # --- Extra check: ALL-CAPS adds emphasis -------------------------------
    plain = engine.analyze_review("This product is terrible and the quality is terrible.")
    loud = engine.analyze_review("This product TERRIBLE and the quality TERRIBLE.")
    if not (loud["overall_compound"] < plain["overall_compound"] or loud["verdict_badge"] == "NEGATIVE"):
        extra_fail.append("ALL-CAPS does not add emphasis over the same lowercase text")
    if loud["verdict_badge"] != "NEGATIVE":
        extra_fail.append("ALL-CAPS sentence should be NEGATIVE")

    # --- Extra check: certainty levels make sense --------------------------
    strong_pos = engine.analyze_review("Best product ever. Works perfectly and I love it.")
    if strong_pos["certainty"] != "High":
        extra_fail.append(f"strong positive should be High certainty, got {strong_pos['certainty']}")
    mixed = engine.analyze_review("The battery is good but the camera is terrible.")
    if mixed["certainty"] not in ("Medium", "High"):
        extra_fail.append(f"clear mixed review should be Medium or High, got {mixed['certainty']}")
    for lvl in ("Low", "Medium", "High"):
        if lvl not in cert_seen:
            extra_fail.append(f"certainty level {lvl} never appeared in the test set")

    # --- Extra check: batch CSV export -------------------------------------
    tmp_dir = tempfile.mkdtemp(prefix="textmood_test_")
    try:
        in_csv = os.path.join(tmp_dir, "reviews.csv")
        out_csv = os.path.join(tmp_dir, "analyzed.csv")
        batch_cases = [
            ("Rahim", "The food was tasty and fresh, but the delivery was late."),
            ("Sara", "The headphones sound is amazing, but the ear pads are uncomfortable and the battery dies too fast."),
            ("Karim", "The milk was expired and the packet was leaking. Very bad condition."),
            ("Nila", "The phone comes with a charger and a case in the box."),
            ("Rafi", "দারুণ প্রোডাক্ট"),
            ("Mim", "Best product ever. Works perfectly!"),
        ]
        with open(in_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["author", "comment"])
            for author, text in batch_cases:
                w.writerow([author, text])
        proc = BatchReviewProcessor(engine)
        summary, results, cols, text_col = proc.process_file(in_csv)
        if len(results) != len(batch_cases):
            extra_fail.append(f"batch processed {len(results)} rows, expected {len(batch_cases)}")
        counts = {k: 0 for k in ("POSITIVE", "MIXED", "NEUTRAL", "NEGATIVE", "UNSUPPORTED")}
        for r in results:
            counts[r["verdict_badge"]] += 1
        if (summary["positive_count"] != counts["POSITIVE"]
                or summary["mixed_count"] != counts["MIXED"]
                or summary["neutral_count"] != counts["NEUTRAL"]
                or summary["negative_count"] != counts["NEGATIVE"]
                or summary["unsupported_count"] != counts["UNSUPPORTED"]):
            extra_fail.append("batch summary counts do not match row verdicts")
        proc.export_csv(results, out_csv)
        data = open(out_csv, encoding="utf-8-sig").read()
        for need in ("Certainty", "Verdict_Reason", "BATCH SUMMARY", "WHAT CAN BE IMPROVED"):
            if need not in data:
                extra_fail.append(f"batch CSV is missing '{need}'")
        if "To improve, focus on" not in data and "No clear complaints" not in data:
            extra_fail.append("batch CSV has no improvement sentence")
        if data.count("The overall mood is") < 4:
            extra_fail.append("batch CSV is missing verdict speeches")
        if any(r.get("certainty") not in CERT_LEVELS for r in results):
            extra_fail.append("batch rows have a bad certainty level")

        # --- Extra check: saved report keeps certainty ----------------------
        db_path = os.path.join(tmp_dir, "test_textmood.db")
        db = TextMoodDatabase(db_path)
        rep_id = db.create_report("Test Report")
        sample = engine.analyze_review("The food was tasty and fresh, but the delivery was late.")
        db.add_entry(rep_id, {
            "text": sample["text"],
            "verdict_badge": sample["verdict_badge"],
            "overall_compound": sample["overall_compound"],
            "dominant_emotion": sample["dominant_emotion"],
            "theme": sample["theme"],
            "verdict_reason": sample["verdict_reason"],
            "certainty": sample["certainty"],
            "liked": "Taste", "disliked": "Delivery",
        })
        entries = db.get_entries(rep_id)
        if not entries or entries[0].get("certainty") != sample["certainty"]:
            extra_fail.append("saved report entry did not keep certainty")
        if entries and entries[0].get("insight_summary") != sample["insight_summary"]:
            extra_fail.append("saved report entry did not keep the verdict speech")
        rep_csv = os.path.join(tmp_dir, "report.csv")
        db.export_report_csv(rep_id, rep_csv)
        rep_data = open(rep_csv, encoding="utf-8-sig").read()
        if "Certainty" not in rep_data or "Verdict_Reason" not in rep_data:
            extra_fail.append("report CSV is missing Certainty or Verdict_Reason")
        if sample["insight_summary"] not in rep_data:
            extra_fail.append("report CSV is missing the verdict speech")
    finally:
        for name in os.listdir(tmp_dir):
            try:
                os.remove(os.path.join(tmp_dir, name))
            except OSError:
                pass
        try:
            os.rmdir(tmp_dir)
        except OSError:
            pass

    print()
    print(f"{'CATEGORY':<18}{'PASSED':>10}{'ACCURACY':>12}")
    print("-" * 40)
    for category, passed, n, pct in summary_rows:
        print(f"{category:<18}{passed:>4}/{n:<5}{pct:>10.1f}%")
    print("-" * 40)
    total_pct = total_pass / total_cases * 100.0 if total_cases else 0.0
    print(f"{'TOTAL':<18}{total_pass:>4}/{total_cases:<5}{total_pct:>10.1f}%")
    print()
    if extra_fail:
        print("EXTRA CHECKS FAILED:")
        for item in extra_fail:
            print("  -", item)
    else:
        print("Extra checks passed: speech rules, ALL-CAPS, certainty, batch CSV, saved report CSV.")
    all_ok = total_pass == total_cases and not extra_fail
    print("RESULT:", "ALL TESTS PASSED" if all_ok else "SOME TESTS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
