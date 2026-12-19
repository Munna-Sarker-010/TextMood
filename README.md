# TextMood — Mood & Review Insight

TextMood is an offline desktop app that reads English text and reviews, then
shows the mood, the emotion mix, the features people like or dislike, and a
plain-language verdict speech.

It needs no internet, no account, and no dataset. All analysis runs on your own
computer with simple, readable rules.

## Features

- **Analyze Mood & Review (live page)**: type a review, message, or thought and
  press Enter. Shows the verdict, mood score, verdict speech, certainty level,
  emotion bars, and liked / neutral / disliked features.
- **Verdict speech**: every result gets a short speech that states the overall
  mood, why the app chose it, what is good, what is bad, and what can be
  improved.
- **Certainty level**: every result shows `Low`, `Medium`, or `High`. It tells
  how sure the app is about the verdict. It uses the strength of the mood and
  the number of clear features. It never lists single words.
- **Five verdicts**: `POSITIVE`, `NEGATIVE`, `MIXED`, `NEUTRAL`, and
  `NOT SUPPORTED` (for text that is not English, for example Bangla).
- **Batch Import**: analyze a CSV or TXT file, or type sentences one per line.
  Shows the mood split, the top problems across all reviews, and a "What can be
  improved" summary. Export the results as CSV with a verdict speech, certainty,
  and a batch summary for every row.
- **Saved Reports**: group saved analyses into reports, see the mood split and
  top features, open any entry for the full speech, and export the report CSV.
- **Link to CSV**: collect comments from a supported public link and analyze
  them in the same way.
- **Dark and light theme**: switch from the sidebar. Dark is the default.
- **Language check**: text in a language other than English gets a short
  message and is not scored.

## How the engine decides

All pages use one shared engine (`mood_engine.py`). It never reports single
"trigger words". The steps are:

1. **Language check**: only English text is analyzed.
2. **Split**: the text is split into sentences and clauses (on words like
   "but", "and", commas, and full stops).
3. **Score each clause**: a word list, phrase list, and grammar rules handle
   negation ("not good"), double negatives ("not bad"), all-caps words
   ("TERRIBLE"), intensifiers ("very"), contrast ("but"), comparisons ("better
   than before"), expectations ("expected more"), exclamation marks, and emojis.
4. **Find features**: words are mapped to features such as battery life, camera,
   delivery, taste, price, staff, or teacher. Unknown features can still be
   read from the sentence ("the locker is bad" -> `Locker`).
5. **Choose the verdict**: if one side clearly has more features, the verdict is
   mostly positive or mostly negative. If the counts tie, or the few opposite
   points are much stronger, the verdict is `MIXED`. Broad words like
   "everything" or "overall" count as a broad judgment.
6. **Build the verdict speech** and the certainty level.

## How to run

Ready-made app (Windows): double-click `TextMood.exe` in the project folder.

From source (Windows, already set up on this computer):

```
venv\Scripts\python.exe app_gui.py
```

The app saves its database next to `TextMood.exe` (or next to `app_gui.py`)
as `textmood_data.db`. If that folder is not writable, it uses the user's
AppData folder.

## Tests

Run the test script from the project folder:

```
venv\Scripts\python.exe test_textmood.py
```

Add `--verbose` to see every case and its verdict. The script checks:

1. Expected verdicts for 62 reviews across product types and moods.
2. Verdict speech rules (overall mood, why, good points, bad points,
   improvement, grammar).
3. Simple language rules: double negatives, comparisons, all-caps emphasis,
   expectations.
4. Certainty level present and valid for each result.
5. Batch CSV export: `Certainty`, `Verdict_Reason`, `BATCH SUMMARY`, and
   `WHAT CAN BE IMPROVED`.
6. Saved report: certainty and verdict speech are stored and exported.

### Test results (December 2026)

| Category | Passed | Accuracy |
|---|---:|---:|
| Positive | 12/12 | 100.0% |
| Mostly positive | 7/7 | 100.0% |
| Mixed | 9/9 | 100.0% |
| Mostly negative | 6/6 | 100.0% |
| Negative | 13/13 | 100.0% |
| Neutral | 6/6 | 100.0% |
| Not English | 3/3 | 100.0% |
| Language rules | 6/6 | 100.0% |
| **Total** | **62/62** | **100.0%** |

All extra checks also passed: speech rules, ALL-CAPS, certainty, batch CSV,
and saved report CSV.

### Large final test (December 2026)

A bigger auto-generated test set was also run:

| Test | Cases | Result |
|---|---:|---:|
| Mixed products and moods (phones, food, hotel, course, app, and more) | 382 | 382/382 (100%) |
| Volume test across 23 product types (phones to banks and doctor visits) | 1,128 | 1,128/1,128 (100%) |
| Batch file of 1,500 rows | 1,128 rows | exported in 0.41 s |
| Batch file of 400 rows in the app window | 400 rows | exported with speech and certainty |
| Odd inputs (empty text, emoji, numbers, links, long text, mixed language) | 23 | no crash |
| App flow (live, reports, batch, typed batch, TXT, modals, export, theme) | 26 checks | all passed |

Note: these test sets are written by the developer to check the rules and catch
regressions. They are not a dataset of unseen reviews. Accuracy on new, unusual
text can be lower.

## Known limits

TextMood is rule-based, not machine-learning. It is reliable on normal review
sentences in English, but these cases can be misread:

- **Sarcasm**: "Great, it broke in one day."
- **Very new slang** or heavy typing mistakes.
- **Mixed opinions in one sentence with no clear clue** where one side starts
  and the other ends.
- **Unknown product features** use the plain word as the label.
- **Very long, complex sentences** with many "and", "but", and "though" parts.
- **One feature praised and blamed in the same review**: both sides are kept
  so the verdict can become `MIXED` even when one side is mild.

## Project files

| File | Purpose |
|---|---|
| `app_gui.py` | Desktop app and all pages |
| `mood_engine.py` | Shared analysis engine, verdict rules, verdict speech, certainty |
| `mood_lexicon.py` | Word list, phrase list, emotions, themes |
| `mood_aspects.py` | Feature (aspect) list |
| `aspect_analyzer.py`, `sentiment_engine.py` | Thin wrappers around the shared engine |
| `batch_processor.py` | Batch analysis, summary, CSV export |
| `storage.py` | Local SQLite reports and entries |
| `link_fetcher.py` | Collects comments from supported links |
| `test_textmood.py` | Test script with accuracy table |
| `TextMood.spec` | PyInstaller build file for `TextMood.exe` |

The `vaderSentiment` folder is an open-source English sentiment word list
included for offline use.
