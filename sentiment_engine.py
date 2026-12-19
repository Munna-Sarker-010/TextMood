"""
Universal Human Sentiment & Emotion Intelligence Engine for TextMood.

This module is a thin wrapper around mood_engine.MoodBrain. The live
Analyze page, Batch Import, Link to CSV and Saved Reports all use the
same analysis core, so every page gives the same result.
"""

from mood_engine import get_brain
from mood_lexicon import (  # kept for other code that imports these names
    EMOTION_LEXICONS, THEME_INDICATORS, POSITIVE_WORDS, NEGATIVE_WORDS,
)


class UniversalSentimentEngine:
    def __init__(self, vader_analyzer=None):
        self.vader = vader_analyzer
        lex = getattr(vader_analyzer, "lexicon", None) if vader_analyzer else None
        self.brain = get_brain(vader_lexicon=lex)

    def analyze_text(self, text):
        return self.brain.analyze(text)


if __name__ == "__main__":
    eng = UniversalSentimentEngine()
    samples = [
        "It's a beautiful day!",
        "I have too many deadlines and I feel completely exhausted.",
        "The team meeting was productive, but we still have a lot of work ahead.",
        "I like the phone, but the camera can be better, but I love the battery health and performance.",
    ]
    for s in samples:
        res = eng.analyze_text(s)
        print("\n--- TEXT:", s)
        print("Verdict:", res["verdict_emoji"], res["verdict_badge"], f"({res['overall_compound']:+.2f})")
        print("Dominant Emotion:", res["dominant_emotion"])
        print("Theme:", res["theme"])
        print("Insight:", res["insight_summary"])
        print("Emotions:", res["emotions"][:4])
