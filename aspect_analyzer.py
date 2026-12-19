"""
Aspect and Sentiment Diagnostic Engine for TextMood.

This module is a thin wrapper around mood_engine.MoodBrain. It keeps the
ReviewDiagnosticsEngine name used by Batch Import and Saved Reports.
"""

from mood_engine import get_brain
from mood_aspects import ASPECT_CATEGORIES, SPEED_ADJECTIVES  # noqa: F401
from mood_lexicon import NEUTRAL_MODIFIERS  # noqa: F401

# Older names kept so existing code or user scripts still import cleanly.
NEGATIVE_INDICATORS = set()
POSITIVE_INDICATORS = set()
NEGATIVE_PHRASES = set()


class ReviewDiagnosticsEngine:
    def __init__(self, vader_analyzer=None):
        self.analyzer = vader_analyzer
        lex = getattr(vader_analyzer, "lexicon", None) if vader_analyzer else None
        self.brain = get_brain(vader_lexicon=lex)

    def analyze_review(self, text):
        return self.brain.analyze(text)
