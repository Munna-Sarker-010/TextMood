"""
TextMood Mood Engine - English mood and review analysis (fully offline).

How it works:
1. Check that the text is English (other languages get a short message).
2. Split the text into sentences and clauses (on "but", "and", commas, etc.).
3. Score each clause with a large word list, phrase list and grammar rules:
   negation, intensifiers, contrast words, exclamation marks and emojis.
4. Find the features (aspects) in the text and judge each one.
5. Build the verdict, mood score, emotion shares, topic, likes/dislikes
   and a plain-language summary. No single "trigger word" is ever reported.
"""

import math
import os
import re
import sys
import unicodedata
from collections import Counter

from mood_lexicon import (
    POSITIVE_WORDS, NEGATIVE_WORDS, PHRASE_LIST, NEGATORS, INTENSIFIERS, DIMINISHERS,
    NEUTRAL_MODIFIERS, EMOTION_LEXICONS, EMOTION_POSITIVE, THEME_INDICATORS,
    EMOJI_WEIGHTS, BANGLISH_WORDS, ENGLISH_COMMON, COMMON_STOPWORDS,
    CONTRAST_CONNECTORS, CONCESSION_CONNECTORS,
)
from mood_aspects import ASPECT_CATEGORIES, SPEED_ADJECTIVES

WORD_RE = re.compile(r"[^\W\d_]+(?:['\-][^\W\d_]+)*", re.UNICODE)
SENT_SPLIT_RE = re.compile(r"[.!?;]+|\n+")
CONTRAST_RE = re.compile(
    r"\b(but|however|although|though|even though|yet|whereas|while|except)\b", re.I)
CLAUSE_SPLIT_RE = re.compile(r"[,;]|\b(?:and|plus|also)\b", re.I)
# A sentence that talks about "everything", "overall" or "all" good parts.
BROAD_RE = re.compile(
    r"\b(everything|overall|whole|rest|mostly)\b"
    r"|\ball\s+(?:the|of|about|features|aspects|parts|good|great|fine|nice|perfect|okay|ok)\b",
    re.I)
GENERIC_ASPECTS = {"General Experience", "Positive Part", "Negative Part"}
# Feature names changed to natural words inside the verdict sentence.
SPEECH_NAMES = {
    "Sound & Audio": "sound quality", "Screen & Display": "screen",
    "Color & Look": "color", "Design & Aesthetics": "design",
    "Fabric & Texture": "fabric", "Sizing & Fit": "fit",
    "Weight & Portability": "weight", "Shipping & Delivery": "delivery",
    "Smell & Odor": "smell", "Taste & Flavor": "taste", "Food Quality": "food",
    "Coffee Quality": "coffee", "Case & Cover": "cover", "Room & Comfort": "room",
    "Breakfast & Food": "breakfast", "Staff & Service": "staff",
    "Price & Value": "price", "Overall Quality": "overall quality",
    "Course & Content": "course content", "Teacher & Support": "teaching",
    "Story & Plot": "story", "Speaker & Audio": "speaker",
    "Refund & Return": "refund",     "Login & Authentication": "login",
    "Mobile App": "app", "Fit & Ergonomics": "fit",
    "Build Quality": "build quality", "Video Quality": "video quality",
    "App Stability": "app stability",
}
# Product nouns are the subject of a sentence. When the same clause names a
# real feature ("the sunscreen smells bad"), the product noun is not a second feature.
PRODUCT_NOUN_LABELS = {
    "Phone", "Mobile App", "Laptop", "Washing Machine", "Refrigerator", "Freezer",
    "Sunscreen", "Shampoo", "Soap", "Lotion", "Shirt", "Pants", "Jeans", "Dress",
    "Shoes", "Saree", "Kurti", "Panjabi", "Hoodie", "Jacket", "Bag", "Backpack",
    "Wallet", "Sunglasses", "Jewelry", "Bicycle", "Mattress", "Drill", "Medicine",
    "TV", "Air Conditioner", "Kettle", "Vacuum Cleaner", "Microwave",
    "Speaker & Audio", "Packaging",
}
DEVICE_WORDS = {"phone", "mobile", "smartphone", "device", "laptop", "computer", "pc",
                "tablet", "washing machine", "fridge", "refrigerator"}
# These words describe a feature as an adjective. When a clause also names the
# object ("the fan is noisy"), the adjective feature is the real complaint.
ADJECTIVE_ASPECT_WORDS = {"noisy", "heavy", "lightweight", "tasty", "expensive",
                          "pricey", "cheap", "heats up", "overheats", "cools"}
# Words that are never a product feature when guessed from a sentence.
ASPECT_IGNORE = {"pain", "time", "day", "days", "week", "month", "year", "today",
                 "yesterday", "tomorrow", "thing", "something", "anything", "nothing",
                 "everything", "way", "lot", "bit", "one", "two", "three"}
# Taste and texture words that can stand alone as a feature ("delicious and fresh").
ADJ_FEATURE_MAP = {
    "fresh": "Freshness", "juicy": "Texture", "crispy": "Texture",
    "crunchy": "Texture", "creamy": "Texture", "tasty": "Taste & Flavor",
    "delicious": "Taste & Flavor", "yummy": "Taste & Flavor",
    "flavorful": "Taste & Flavor", "flavourful": "Taste & Flavor",
    "fragrant": "Smell & Odor", "aromatic": "Smell & Odor",
}

POS = "POSITIVE"
NEG = "NEGATIVE"
NEU = "NEUTRAL"
MIX = "MIXED"
UNS = "UNSUPPORTED"

VERDICT_STYLE = {
    POS: ("#10b981", "😃"),
    NEG: ("#ef4444", "😔"),
    NEU: ("#38bdf8", "😐"),
    MIX: ("#f59e0b", "⚖️"),
    UNS: ("#94a3b8", "🌐"),
}

UNSUPPORTED_MESSAGE = "Language not supported. TextMood works with English text only."

# Group phrases by their first word so matching stays fast on big files.
COPLA_VERBS = {"is", "was", "are", "were", "be", "been", "being", "feels", "feel", "felt",
                "seems", "seem", "seemed", "looks", "look", "looked", "has", "have", "had",
                "gets", "get", "got", "lasts", "last", "lasted", "stays", "stay", "stayed"}

PHRASES_BY_FIRST = {}
for _p, _wt in PHRASE_LIST:
    _first = _p.split()[0]
    PHRASES_BY_FIRST.setdefault(_first, []).append((_p, _wt))
del _p, _wt, _first


def _normalize(text):
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip()


def _token_spans(text):
    return [(m.group(0).lower(), m.start(), m.end()) for m in WORD_RE.finditer(text)]


class MoodBrain:
    """One shared brain for all TextMood analysis."""

    def __init__(self, vader_lexicon=None):
        self.lexicon = {}
        self.emotion_map = {}
        for name, words in EMOTION_LEXICONS.items():
            for w in words:
                self.emotion_map.setdefault(w, []).append(name)
        self._load_lexicon(vader_lexicon)
        self._known_words = set(ENGLISH_COMMON) | set(self.lexicon)
        self._known_words |= set(ASPECT_CATEGORIES) | set(self.emotion_map)
        self._known_words |= set(NEUTRAL_MODIFIERS) | set(INTENSIFIERS) | set(DIMINISHERS)
        self._known_words |= set(NEGATORS)
        theme_words = set()
        for words in THEME_INDICATORS.values():
            theme_words |= words
        self._theme_words = [set(w) for w in THEME_INDICATORS.values()]
        self._theme_names = list(THEME_INDICATORS.keys())
        self._theme_words_all = theme_words

    # ----------------------------------------------------------
    # Lexicon and language
    # ----------------------------------------------------------
    def _load_lexicon(self, provided):
        raw = provided if provided else self._read_vader_lexicon()
        for word, val in raw.items():
            if not isinstance(word, str) or not WORD_RE.fullmatch(word.lower()):
                continue
            try:
                val = float(val)
            except (TypeError, ValueError):
                continue
            scaled = max(-1.0, min(1.0, val / 3.2))
            if abs(scaled) >= 0.08:
                self.lexicon[word.lower()] = scaled
        for word, weight in POSITIVE_WORDS.items():
            if word not in NEGATORS:
                self.lexicon[word] = float(weight)
        for word, weight in NEGATIVE_WORDS.items():
            if word not in NEGATORS:
                self.lexicon[word] = -float(weight)
        for word in NEGATORS:
            self.lexicon.pop(word, None)
        # Feature nouns like "quality" and "content" name a feature, not a mood.
        for word in ("quality", "content"):
            self.lexicon.pop(word, None)

    @staticmethod
    def _read_vader_lexicon():
        try:
            from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
            analyzer = SentimentIntensityAnalyzer()
            if analyzer.lexicon:
                return analyzer.lexicon
        except Exception:
            pass
        candidates = []
        base = getattr(sys, "_MEIPASS", None)
        if base:
            candidates.append(os.path.join(base, "vader_lexicon.txt"))
            candidates.append(os.path.join(base, "vaderSentiment", "vader_lexicon.txt"))
        here = os.path.dirname(os.path.abspath(__file__))
        candidates.append(os.path.join(here, "vader_lexicon.txt"))
        candidates.append(os.path.join(here, "vaderSentiment", "vader_lexicon.txt"))
        for path in candidates:
            if not os.path.exists(path):
                continue
            lex = {}
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    for line in f:
                        parts = line.rstrip("\n").split("\t")
                        if len(parts) >= 2:
                            try:
                                lex[parts[0]] = float(parts[1])
                            except ValueError:
                                pass
            except OSError:
                pass
            if lex:
                return lex
        return {}

    def is_english(self, text):
        for ch in text:
            if ch.isalpha():
                try:
                    if "LATIN" not in unicodedata.name(ch):
                        return False
                except ValueError:
                    return False
        tokens = [t for t, _, _ in _token_spans(_normalize(text))]
        if not tokens:
            return True
        known = sum(1 for t in tokens if t in self._known_words)
        banglish = sum(1 for t in set(tokens) if t in BANGLISH_WORDS and t not in self._known_words)
        if banglish >= 2:
            return False
        if banglish >= 1 and known == 0:
            return False
        if len(tokens) >= 3 and known / len(tokens) < 0.2:
            return False
        return True

    # ----------------------------------------------------------
    # Main analysis
    # ----------------------------------------------------------
    def analyze(self, text):
        if not isinstance(text, str):
            return None
        original = text.strip()
        if not original:
            return None
        if not self.is_english(original):
            return self._unsupported_result(original)

        norm = _normalize(original)
        sentences = [s.strip() for s in SENT_SPLIT_RE.split(norm) if s.strip()]
        if not sentences:
            return self._neutral_empty(original)
        clauses = []
        for si, sent in enumerate(sentences):
            clauses.extend(self._split_clauses(sent, si))
        for c in clauses:
            self._score_clause(c)
            # "Average product, nothing special." is a neutral remark, not a complaint.
            toks = set(WORD_RE.findall(c["text"].lower()))
            if (toks & set(NEUTRAL_MODIFIERS) and not (toks & set(NEGATORS))
                    and abs(c["score"]) < 0.35):
                c["score"] = 0.0

        likes, neutrals, dislikes = self._collect_features(clauses)

        pos_mass = sum(max(c["score"], 0.0) * c["weight"] for c in clauses)
        neg_mass = sum(max(-c["score"], 0.0) * c["weight"] for c in clauses)
        sent_clauses = [c for c in clauses if abs(c["score"]) >= 0.05]
        if sent_clauses:
            wsum = sum(c["weight"] for c in sent_clauses)
            net = sum(c["score"] * c["weight"] for c in sent_clauses) / wsum if wsum else 0.0
        else:
            net = 0.0

        named_likes = [x["aspect"] for x in likes if x["aspect"] not in GENERIC_ASPECTS]
        named_dislikes = [x["aspect"] for x in dislikes if x["aspect"] not in GENERIC_ASPECTS]
        lc, dc = len(named_likes), len(named_dislikes)
        broad_pos = any(c["score"] > 0 and BROAD_RE.search(c["text"]) for c in clauses)
        broad_neg = any(c["score"] < 0 and BROAD_RE.search(c["text"]) for c in clauses)
        both = pos_mass > 0.08 and neg_mass > 0.08
        mostly = False
        if both:
            if broad_pos and not broad_neg and pos_mass >= neg_mass * 0.55:
                # "I like everything but the battery" -> mostly positive
                verdict, mostly = POS, True
            elif broad_neg and not broad_pos and neg_mass >= pos_mass * 0.55:
                verdict, mostly = NEG, True
            elif lc and dc:
                if lc == dc:
                    verdict = MIX
                elif lc > dc:
                    # A few bad parts can still outweigh many good parts.
                    if neg_mass >= pos_mass * 1.8:
                        verdict = MIX
                    else:
                        verdict, mostly = POS, True
                else:
                    if pos_mass >= neg_mass * 1.8:
                        verdict = MIX
                    else:
                        verdict, mostly = NEG, True
            else:
                # No clear feature names: judge by the number of good and bad clauses.
                pos_cl = sum(1 for c in clauses if c["score"] >= 0.15)
                neg_cl = sum(1 for c in clauses if c["score"] <= -0.15)
                if pos_cl and neg_cl:
                    if pos_cl == neg_cl:
                        verdict = MIX
                    elif pos_cl > neg_cl:
                        verdict = MIX if neg_mass >= pos_mass * 1.8 else POS
                        mostly = verdict == POS
                    else:
                        verdict = MIX if pos_mass >= neg_mass * 1.8 else NEG
                        mostly = verdict == NEG
                elif net >= 0.12:
                    verdict = POS
                elif net <= -0.12:
                    verdict = NEG
                else:
                    verdict = NEU
        else:
            if net >= 0.12:
                verdict = POS
            elif net <= -0.12:
                verdict = NEG
            else:
                verdict = NEU

        if verdict == MIX:
            compound = net * 0.7
        elif verdict == POS:
            compound = net if net >= 0.12 else 0.15
        elif verdict == NEG:
            compound = net if net <= -0.12 else -0.15
        else:
            compound = max(-0.1, min(0.1, net))
        compound = round(max(-1.0, min(1.0, compound)), 3)

        # If no feature was found, report the general experience instead.
        if not likes and not neutrals and not dislikes:
            score = round(compound, 3)
            gen = {"aspect": "General Experience", "raw": "experience", "quote": original, "score": score}
            if verdict == MIX:
                likes.append(dict(gen, aspect="Positive Part"))
                dislikes.append(dict(gen, aspect="Negative Part"))
            elif verdict == POS:
                likes.append(gen)
            elif verdict == NEG:
                dislikes.append(gen)
            else:
                neutrals.append(gen)
        elif verdict == MIX:
            score = round(compound, 3)
            gen = {"aspect": "General Experience", "raw": "experience", "quote": original, "score": score}
            if not dislikes:
                dislikes.append(dict(gen, aspect="Negative Part"))
            if not likes:
                likes.append(dict(gen, aspect="Positive Part"))
        elif verdict == POS and not dislikes and neg_mass >= 0.12 and likes:
            # A negative clause without a feature name (e.g. "it makes me sleepy").
            dislikes.append({"aspect": "Negative Part", "raw": "part", "quote": original,
                             "score": -round(abs(compound), 3) or -0.2})
        elif verdict == NEG and not likes and pos_mass >= 0.12 and dislikes:
            likes.append({"aspect": "Positive Part", "raw": "part", "quote": original,
                          "score": round(abs(compound), 3) or 0.2})

        emotions, dominant = self._score_emotions(clauses, verdict)
        theme = self._detect_theme(norm)
        color, emoji = VERDICT_STYLE[verdict]

        certainty = self._certainty_level(verdict, compound, net, lc, dc, pos_mass, neg_mass)

        pos_len = sum(len(c["text"]) for c in clauses if c["score"] > 0.05)
        neg_len = sum(len(c["text"]) for c in clauses if c["score"] < -0.05)
        neu_len = sum(len(c["text"]) for c in clauses if abs(c["score"]) <= 0.05)
        total_len = (pos_len + neg_len + neu_len) or 1
        insight = self._build_verdict_sentence(verdict, compound, mostly, likes, neutrals, dislikes)

        return {
            "verdict_reason": insight,
            "certainty": certainty,
            "mostly": mostly,
            "text": original,
            "language_ok": True,
            "overall_compound": compound,
            "pos_ratio": round(pos_len / total_len, 3),
            "neu_ratio": round(neu_len / total_len, 3),
            "neg_ratio": round(neg_len / total_len, 3),
            "verdict_badge": verdict,
            "verdict_color": color,
            "verdict_emoji": emoji,
            "dominant_emotion": dominant,
            "dominant_emotion_score": emotions[0][1] if emotions else 0,
            "emotions": emotions,
            "theme": theme,
            "pos_triggers": [],
            "neg_triggers": [],
            "insight_summary": insight,
            "likes": likes,
            "neutrals": neutrals,
            "dislikes": dislikes,
            "recommendations": self._build_recommendations(likes, neutrals, dislikes, verdict),
        }

    def _unsupported_result(self, original):
        color, emoji = VERDICT_STYLE[UNS]
        return {
            "text": original,
            "language_ok": False,
            "overall_compound": 0.0,
            "pos_ratio": 0.0,
            "neu_ratio": 1.0,
            "neg_ratio": 0.0,
            "verdict_badge": UNS,
            "verdict_color": color,
            "verdict_emoji": emoji,
            "dominant_emotion": "Neutral",
            "dominant_emotion_score": 0,
            "emotions": [],
            "theme": "General Reflection",
            "pos_triggers": [],
            "neg_triggers": [],
            "insight_summary": UNSUPPORTED_MESSAGE,
            "verdict_reason": UNSUPPORTED_MESSAGE,
            "certainty": "—",
            "likes": [],
            "neutrals": [],
            "dislikes": [],
            "recommendations": [],
        }

    def _neutral_empty(self, original):
        color, emoji = VERDICT_STYLE[NEU]
        return {
            "text": original, "language_ok": True, "overall_compound": 0.0,
            "pos_ratio": 0.0, "neu_ratio": 1.0, "neg_ratio": 0.0,
            "verdict_badge": NEU, "verdict_color": color, "verdict_emoji": emoji,
            "dominant_emotion": "Neutral", "dominant_emotion_score": 0, "emotions": [],
            "theme": "General Reflection", "pos_triggers": [], "neg_triggers": [],
            "insight_summary": "Neutral mood. The text is mostly factual or balanced, with no strong feeling.",
            "verdict_reason": "Neutral mood. The text is mostly factual or balanced, with no strong feeling.",
            "certainty": "High",
            "likes": [], "neutrals": [
                {"aspect": "General Experience", "raw": "experience", "quote": original, "score": 0.0}
            ], "dislikes": [], "recommendations": [],
        }

    @staticmethod
    def _certainty_level(verdict, compound, net, lc, dc, pos_mass, neg_mass):
        """How sure the engine is about the verdict: Low, Medium or High.

        It uses the strength of the mood score and the number of clear
        features. It does not list single words.
        """
        if verdict == UNS:
            return "—"
        named = lc + dc
        if verdict == MIX:
            balance = min(pos_mass, neg_mass) / (max(pos_mass, neg_mass) + 1e-9)
            score = 0.25 + 0.25 * min(1.0, balance) + 0.12 * min(3, named)
            if score >= 0.78:
                return "High"
            return "Medium" if score >= 0.5 else "Low"
        strength = abs(net)
        if verdict == NEU:
            score = 0.72 - strength * 1.1 + 0.06 * min(2, named)
            return "High" if score >= 0.65 else ("Medium" if score >= 0.4 else "Low")
        score = strength * 1.15 + 0.09 * min(3, named)
        if abs(compound) >= 0.45:
            score += 0.08
        if score >= 0.6:
            return "High"
        return "Medium" if score >= 0.3 else "Low"

    # ----------------------------------------------------------
    # Splitting text into clauses
    # ----------------------------------------------------------
    def _split_clauses(self, sent, sent_idx):
        parts = CONTRAST_RE.split(sent)
        n = len(parts)
        clauses = []
        for idx in range(0, n, 2):
            part = parts[idx]
            conn_before = parts[idx - 1].lower() if idx >= 1 else None
            conn_after = parts[idx + 1].lower() if idx + 1 < n else None
            if not part.strip():
                continue
            base = 1.0
            if conn_before in CONTRAST_CONNECTORS:
                base *= 1.3
            if conn_after in CONTRAST_CONNECTORS:
                base *= 0.6
            if conn_after in CONCESSION_CONNECTORS:
                base *= 1.15
            if BROAD_RE.search(part):
                base *= 2.0
            subs = [s.strip(" ,.-\t") for s in CLAUSE_SPLIT_RE.split(part)]
            subs = [s for s in subs if s and WORD_RE.search(s)]
            for k, sub in enumerate(subs):
                weight = base
                if conn_before in CONCESSION_CONNECTORS:
                    weight = base * (0.55 if k == 0 else 1.3)
                clauses.append({"text": sub, "weight": weight, "sentence": sent_idx,
                                "after_contrast": k == 0 and conn_before in CONTRAST_CONNECTORS,
                                "before_contrast": conn_after in CONTRAST_CONNECTORS})
        return clauses

    # ----------------------------------------------------------
    # Scoring one clause
    # ----------------------------------------------------------
    def _score_clause(self, c):
        raw = c["text"]
        low = raw.lower()
        spans = []
        phrase_weights = []
        total = 0.0
        # True when a negative phrase starts with a negator ("not good").
        # Then a feature noun like "quality" is the subject, not praise.
        negated_phrase = False

        tokens_raw = _token_spans(low)
        token_words = {t for t, _, _ in tokens_raw}
        cand_set = set()
        for t in token_words:
            cand_set.update(PHRASES_BY_FIRST.get(t, ()))
        # Longest phrase first. For equal length, the stronger phrase wins, so
        # the result never depends on set order.
        candidates = sorted(cand_set, key=lambda item: (-len(item[0]), -abs(item[1]), item[0]))
        for phrase, weight in candidates:
            start = 0
            while True:
                i = low.find(phrase, start)
                if i < 0:
                    break
                j = i + len(phrase)
                start = j if j > i else i + 1
                before_ok = i == 0 or not low[i - 1].isalnum()
                after_ok = j >= len(low) or not low[j].isalnum()
                if not (before_ok and after_ok):
                    continue
                if any(not (j <= a or i >= b) for a, b in spans):
                    continue
                # A phrase after a negation flips its meaning.
                words_before = low[:i].split()
                prev = words_before[-1] if words_before else ""
                eff_weight = weight
                if prev in NEGATORS:
                    eff_weight = -weight * 0.8 if weight > 0 else -weight * 0.6
                spans.append((i, j))
                phrase_weights.append(eff_weight)
                total += eff_weight
                if eff_weight < 0:
                    first_word = phrase.split()[0]
                    if first_word in NEGATORS:
                        negated_phrase = True

        emoji_total = 0.0
        for ch in raw:
            w = EMOJI_WEIGHTS.get(ch)
            if w:
                emoji_total += w
        total += emoji_total

        neg_left = 0
        intens = 1.0
        intens_left = 0
        hits = []
        tokens_meta = []
        orig_tokens = _token_spans(raw)
        # Words that are part of a known two-word feature name ("vacuum cleaner",
        # "air conditioner") describe the product, not a mood.
        aspect_word_idx = set()
        n_toks = len(tokens_raw)
        for i in range(n_toks - 1):
            if tokens_raw[i + 1][1] - tokens_raw[i][2] > 1:
                continue
            pair = tokens_raw[i][0] + " " + tokens_raw[i + 1][0]
            if pair in ASPECT_CATEGORIES and ASPECT_CATEGORIES[pair] in PRODUCT_NOUN_LABELS:
                aspect_word_idx.add(i)
                aspect_word_idx.add(i + 1)
        for i in range(n_toks - 2):
            if (tokens_raw[i + 1][1] - tokens_raw[i][2] > 1
                    or tokens_raw[i + 2][1] - tokens_raw[i + 1][2] > 1):
                continue
            triple = tokens_raw[i][0] + " " + tokens_raw[i + 1][0] + " " + tokens_raw[i + 2][0]
            if triple in ASPECT_CATEGORIES and ASPECT_CATEGORIES[triple] in PRODUCT_NOUN_LABELS:
                aspect_word_idx.update((i, i + 1, i + 2))
        for idx_tok, (tok, ts, te) in enumerate(tokens_raw):
            otok = orig_tokens[idx_tok][0] if idx_tok < len(orig_tokens) else tok
            # ALL-CAPS words add emphasis: "TERRIBLE" is stronger than "terrible".
            caps = len(otok) >= 3 and otok.isupper() and any(ch.isalpha() for ch in otok)
            in_span = any(not (te <= a or ts >= b) for a, b in spans)
            if in_span:
                tokens_meta.append((tok, False, 1.0, True))
                continue
            if tok in NEGATORS:
                neg_left = 3
                intens = 1.0
                intens_left = 0
                tokens_meta.append((tok, True, 1.0, False))
                continue
            if tok in INTENSIFIERS:
                base_i = intens if intens_left > 0 else 1.0
                intens = min(2.0, base_i * INTENSIFIERS[tok])
                intens_left = 2
                tokens_meta.append((tok, neg_left > 0, 1.0, False))
                continue
            if tok in DIMINISHERS:
                base_i = intens if intens_left > 0 else 1.0
                intens = max(0.4, base_i * DIMINISHERS[tok])
                intens_left = 2
                tokens_meta.append((tok, neg_left > 0, 1.0, False))
                continue
            val = None if idx_tok in aspect_word_idx else self.lexicon.get(tok)
            if val and not (val > 0 and negated_phrase and tok in ASPECT_CATEGORIES):
                cap_scale = 1.25 if caps else 1.0
                if neg_left > 0:
                    signed = -val * 0.8 * cap_scale
                    negated = True
                    used_i = 1.0
                else:
                    used_i = intens if intens_left > 0 else 1.0
                    signed = val * used_i * cap_scale
                    negated = False
                total += signed
                hits.append((tok, signed, negated, used_i))
                tokens_meta.append((tok, negated, used_i, False))
                neg_left = 0
                intens = 1.0
                intens_left = 0
            else:
                tokens_meta.append((tok, neg_left > 0, intens if intens_left > 0 else 1.0, False))
                if neg_left > 0:
                    neg_left -= 1
                if intens_left > 0:
                    intens_left -= 1

        # "the camera is not" - a sentence that ends on a negation is negative.
        if not hits and not phrase_weights and emoji_total == 0.0:
            last_tok = tokens_meta[-1][0] if tokens_meta else ""
            if last_tok in NEGATORS:
                total -= 0.5

        excl = min(2, raw.count("!"))
        total *= (1.0 + 0.12 * excl)
        c["score"] = math.tanh(total * 0.9)
        c["hits"] = hits
        c["phrase_weights"] = phrase_weights
        c["tokens_meta"] = tokens_meta

    # ----------------------------------------------------------
    # Feature (aspect) detection
    # ----------------------------------------------------------
    def _extract_aspects(self, text):
        low = text.lower()
        found = []
        consumed = set()
        toks = _token_spans(low)
        for i in range(len(toks)):
            if i in consumed:
                continue
            hit = None
            for span_len in (3, 2, 1):
                if i + span_len > len(toks):
                    continue
                # only join words that sit next to each other
                if span_len > 1:
                    gap_ok = True
                    for k in range(i, i + span_len - 1):
                        if toks[k + 1][1] - toks[k][2] > 1:
                            gap_ok = False
                            break
                    if not gap_ok:
                        continue
                phrase = " ".join(toks[k][0] for k in range(i, i + span_len))
                label = ASPECT_CATEGORIES.get(phrase)
                if label is None and span_len == 1:
                    w = toks[i][0]
                    if w.endswith("s") and len(w) > 3 and w[:-1] in ASPECT_CATEGORIES:
                        label = ASPECT_CATEGORIES[w[:-1]]
                    elif (w + "s") in ASPECT_CATEGORIES:
                        label = ASPECT_CATEGORIES[w + "s"]
                if label:
                    hit = (phrase, label, span_len)
                    break
            if hit:
                phrase, label, span_len = hit
                found.append((phrase, label))
                for k in range(i, i + span_len):
                    consumed.add(k)
        if found:
            others = [f for f in found if f[0] not in SPEED_ADJECTIVES]
            if others:
                found = others
            real = [f for f in found if f[1] not in PRODUCT_NOUN_LABELS]
            if real:
                found = real
            adj_only = [f for f in found if f[0] in ADJECTIVE_ASPECT_WORDS]
            if adj_only and len(found) > 1:
                found = adj_only
            # "The phone is slow" is a complaint about performance.
            if found and all(f[0] in DEVICE_WORDS for f in found):
                speed_toks = [t for t, _, _ in toks if t in SPEED_ADJECTIVES]
                if speed_toks:
                    return [(speed_toks[0], "Performance")]
            # Two labels that speak as one word ("Sizing & Fit" and
            # "Fit & Ergonomics" -> "fit") count as one feature.
            unique = []
            seen_speech = set()
            for phrase, label in found:
                key = SPEECH_NAMES.get(label, label).lower()
                if key in seen_speech:
                    continue
                seen_speech.add(key)
                unique.append((phrase, label))
            return unique

        for tok in (t for t, _, _ in toks):
            label = ADJ_FEATURE_MAP.get(tok)
            if label:
                return [(tok, label)]
            if tok in ("loud", "louder", "loudest", "noisy"):
                return [(tok, "Noise Level")]

        # Dynamic fallback for features that are not in the dictionary
        m = re.search(
            r"\b(?:the|this|that|my|our|your)\s+([^\W\d_]+)\s+"
            r"(?:is|was|are|were|feels?|felt|seems?|seemed|looks?|looked)\b", low)
        if not m:
            m = re.search(r"\b([^\W\d_]+)\s+(?:is|was|are|were|feels?|felt)\b", low)
        if not m:
            m = re.search(
                r"\b(?:like|love|hate|dislike|enjoy|prefer|recommend)\s+"
                r"(?:the\s+|this\s+|my\s+|our\s+)?([^\W\d_]+)\b", low)
        if m:
            word = m.group(1).lower()
            if (word not in COMMON_STOPWORDS and word not in NEGATORS and len(word) > 2
                    and word not in INTENSIFIERS and word not in ASPECT_IGNORE):
                return [(word, word.capitalize())]
        return []

    def _collect_features(self, clauses):
        likes, neutrals, dislikes = [], [], []
        seen = set()
        for c in clauses:
            c["aspects"] = self._extract_aspects(c["text"])
        by_sent = {}
        for c in clauses:
            by_sent.setdefault(c["sentence"], []).append(c)
        for clist in by_sent.values():
            for idx, c in enumerate(clist):
                if not c["aspects"]:
                    continue
                score = c["score"]
                low = c["text"].lower()
                has_neutral = any(
                    re.search(r"\b" + re.escape(w) + r"\b", low) for w in NEUTRAL_MODIFIERS)
                tokens_meta = c.get("tokens_meta", [])
                has_neg = any(t[0] in NEGATORS and not t[3] for t in tokens_meta)
                has_own_words = bool(
                    c.get("hits") or c.get("phrase_weights") or has_neg)
                if has_neutral and not has_own_words:
                    score = 0.0
                elif abs(score) < 0.1 and not has_own_words:
                    inherited = None
                    if c.get("after_contrast"):
                        # "I like everything but the battery" -> the battery is
                        # the bad part, opposite of the part before "but".
                        for j in range(idx - 1, -1, -1):
                            if abs(clist[j]["score"]) >= 0.1:
                                inherited = -clist[j]["score"] * 0.9
                                break
                    if inherited is None:
                        for j in range(idx - 1, -1, -1):
                            if abs(clist[j]["score"]) >= 0.1:
                                inherited = clist[j]["score"]
                                break
                    if inherited is None and not c.get("before_contrast"):
                        # A clause before "but" must not take the mood of the
                        # clause after "but".
                        for j in range(idx + 1, len(clist)):
                            if abs(clist[j]["score"]) >= 0.1:
                                inherited = clist[j]["score"]
                                break
                    if inherited is not None:
                        score = inherited
                if has_neutral and abs(score) < 0.35:
                    score = 0.0
                c["score"] = score
                if score >= 0.12:
                    group = "like"
                elif score <= -0.12:
                    group = "dislike"
                else:
                    group = "neutral"
                for raw, label in c["aspects"]:
                    # The same feature can be liked in one part and disliked in
                    # another part (for example price). Keep the two sides apart.
                    key = (group, label.lower())
                    if key in seen:
                        continue
                    seen.add(key)
                    entry = {"aspect": label, "raw": raw, "quote": c["text"],
                             "score": round(score, 3)}
                    if group == "like":
                        likes.append(entry)
                    elif group == "dislike":
                        dislikes.append(entry)
                    else:
                        neutrals.append(entry)
        return likes, neutrals, dislikes

    # ----------------------------------------------------------
    # Emotions, topic, insight and recommendations
    # ----------------------------------------------------------
    def _score_emotions(self, clauses, verdict):
        if verdict == NEU:
            return [], "Neutral"
        totals = {name: 0.0 for name in EMOTION_LEXICONS}
        for c in clauses:
            local = {name: 0.0 for name in EMOTION_LEXICONS}
            for tok, negated, intens, in_span in c.get("tokens_meta", []):
                if in_span or tok in NEGATORS:
                    continue
                names = self.emotion_map.get(tok)
                if not names:
                    continue
                eff = intens if intens > 0 else 1.0
                for name in names:
                    if negated:
                        target = "Sadness" if name in EMOTION_POSITIVE else "Peace"
                        local[target] += 0.8 * eff
                    else:
                        local[name] += eff
            for tok, signed, negated, used_i in c.get("hits", []):
                if tok in self.emotion_map:
                    continue
                if signed > 0:
                    local["Joy"] += 0.55 * signed
                    local["Trust"] += 0.35 * signed
                else:
                    local["Sadness"] += 0.55 * abs(signed)
                    local["Anger"] += 0.35 * abs(signed)
            for pw in c.get("phrase_weights", []):
                if pw > 0:
                    local["Joy"] += 0.55 * pw
                    local["Trust"] += 0.3 * pw
                else:
                    local["Sadness"] += 0.55 * abs(pw)
                    local["Anger"] += 0.3 * abs(pw)
            w = c["weight"]
            for name in local:
                totals[name] += local[name] * w

        grand = sum(totals.values())
        if grand <= 0.01:
            return [], "Neutral"
        if verdict == MIX:
            pos_sum = sum(totals[n] for n in EMOTION_POSITIVE)
            neg_sum = sum(totals[n] for n in totals if n not in EMOTION_POSITIVE)
            if neg_sum <= 0.01:
                totals["Sadness"] += 0.18 * grand
            if pos_sum <= 0.01:
                totals["Joy"] += 0.18 * grand
            grand = sum(totals.values())

        raw_pct = {name: totals[name] * 100.0 / grand for name in totals}
        floors = {name: int(raw_pct[name]) for name in raw_pct}
        rest = 100 - sum(floors.values())
        order = sorted(raw_pct, key=lambda n: raw_pct[n] - floors[n], reverse=True)
        for name in order[:rest]:
            floors[name] += 1
        emotions = sorted(
            [(name, val) for name, val in floors.items() if val > 0],
            key=lambda x: x[1], reverse=True)
        if not emotions:
            return [], "Neutral"
        dominant = emotions[0][0]
        if verdict == MIX:
            pos_best = max(((n, s) for n, s in emotions if n in EMOTION_POSITIVE),
                           key=lambda x: x[1], default=None)
            neg_best = max(((n, s) for n, s in emotions if n not in EMOTION_POSITIVE),
                           key=lambda x: x[1], default=None)
            if pos_best and neg_best:
                dominant = f"{pos_best[0]} + {neg_best[0]}"
        return emotions, dominant

    def _detect_theme(self, norm):
        tokens = [t for t, _, _ in _token_spans(norm)]
        counts = Counter(tokens)
        best_name = None
        best_score = 0
        for name, words in zip(self._theme_names, self._theme_words):
            score = sum(counts[w] for w in counts if w in words)
            if score > best_score or (score == best_score and score > 0
                                      and name == "Customer & Product Experience"):
                best_score = score
                best_name = name
        return best_name or "General Reflection"

    @staticmethod
    def _join_names(entries, limit=3):
        generic = {"General Experience", "Positive Part", "Negative Part"}
        names = []
        for e in entries:
            name = e.get("aspect", "")
            if name and name not in names and name not in generic:
                names.append(name)
        return ", ".join(names[:limit])

    @staticmethod
    def _aspect_names(entries, limit=5):
        """Clean, lower-case feature names for the verdict sentence."""
        names = []
        for e in entries:
            name = e.get("aspect", "")
            if not name or name in GENERIC_ASPECTS or name in names:
                continue
            name = " ".join(w if (len(w) > 1 and w.isupper()) else w.lower()
                            for w in name.split(" "))
            name = SPEECH_NAMES.get(e.get("aspect", ""), name)
            name = name.replace(" & ", " and ")
            names.append(name)
            if len(names) >= limit:
                break
        # Remove duplicates after the speech-name change (for example two sound labels).
        unique = []
        for n in names:
            if n not in unique:
                unique.append(n)
        return unique

    @staticmethod
    def _join_words(names):
        if not names:
            return ""
        if len(names) == 1:
            return names[0]
        tail = ", and " if " and " in names[-1] else " and "
        if len(names) == 2 and " and " in names[0]:
            tail = ", and "
        return ", ".join(names[:-1]) + tail + names[-1]

    @staticmethod
    def _improve_sentence(names):
        words = MoodBrain._join_words(names[:3])
        if len(names) == 1:
            return f"To make it better, the {words} can be improved."
        return f"To make it better, the {words} can be improved."

    @staticmethod
    def _neutral_sentence(names):
        if len(names) == 1:
            return f"The reviewer also mentions the {names[0]} without a clear like or dislike."
        return (f"The reviewer also mentions the {MoodBrain._join_words(names)} "
                f"without a clear like or dislike.")

    def _build_verdict_sentence(self, verdict, compound, mostly, likes, neutrals, dislikes):
        """Full verdict speech: why this mood, what is good, what is not, what to improve."""
        liked = self._aspect_names(likes, 5)
        disliked = self._aspect_names(dislikes, 5)
        neutral = self._aspect_names(neutrals, 4)
        sentences = []

        if verdict == MIX:
            sentences.append(
                "The overall mood is mixed, because the review has both good points and bad points.")
            if liked:
                sentences.append(f"The reviewer likes the {self._join_words(liked)}.")
            else:
                sentences.append("The reviewer is happy with some parts of the experience.")
            if disliked:
                sentences.append(f"The reviewer is not happy with the {self._join_words(disliked)}.")
            else:
                sentences.append("The reviewer is not happy with some parts of the experience.")
            if not disliked and dislikes:
                sentences.append("To make it better, the main problem in the review should be fixed.")
            if len(liked) >= 2 and len(disliked) * 2 <= len(liked):
                sentences.append(
                    "The reviewer likes more features than they dislike, but the complaints are "
                    "strong enough to make the review mixed.")
            elif len(disliked) >= 2 and len(liked) * 2 <= len(disliked):
                sentences.append(
                    "The reviewer dislikes more features than they like, but the good points are "
                    "strong enough to make the review mixed.")
            elif compound >= 0.12:
                sentences.append("The good points are a little stronger than the bad points.")
            elif compound <= -0.12:
                sentences.append("The bad points are a little stronger than the good points.")
            else:
                sentences.append("The good points and the bad points are almost equal.")
            if disliked:
                sentences.append(self._improve_sentence(disliked))
            if liked:
                pronoun = "it" if len(liked) == 1 else "them"
                sentences.append(
                    f"The {self._join_words(liked)} should be kept, because the reviewer is happy with {pronoun}.")
            if neutral:
                sentences.append(self._neutral_sentence(neutral))
            return " ".join(sentences)

        if verdict == POS:
            if mostly and disliked:
                sentences.append(
                    "The overall mood is mostly positive, because the good points are stronger than the small complaint.")
            else:
                sentences.append("The overall mood is positive, because the review has clear good points.")
            if liked:
                sentences.append(f"The reviewer is happy with the {self._join_words(liked)}.")
            else:
                sentences.append("The reviewer is happy with the overall experience.")
            if disliked:
                sentences.append(
                    f"The reviewer is not happy with the {self._join_words(disliked)}, but this is only a small negative part.")
                sentences.append(self._improve_sentence(disliked))
            elif dislikes:
                sentences.append(
                    "The reviewer is not happy with a small part of the experience.")
                sentences.append("To make it better, the main problem in the review should be fixed.")
            else:
                sentences.append("No clear problem is mentioned in the review.")
            if neutral:
                sentences.append(self._neutral_sentence(neutral))
            return " ".join(sentences)

        if verdict == NEG:
            if mostly and liked:
                sentences.append(
                    "The overall mood is mostly negative, because the problems are stronger than the small good point.")
            else:
                sentences.append("The overall mood is negative, because the review has clear problems.")
            if disliked:
                sentences.append(f"The reviewer is not happy with the {self._join_words(disliked)}.")
                if len(disliked) >= 2:
                    sentences.append("These problems make the experience disappointing.")
            else:
                sentences.append("The reviewer is not happy with the overall experience.")
            if liked:
                sentences.append(
                    f"The reviewer still likes the {self._join_words(liked)}, but the problems are bigger.")
            elif likes:
                sentences.append(
                    "The reviewer still likes a small part of the experience, but the problems are bigger.")
            if disliked:
                sentences.append(self._improve_sentence(disliked))
            else:
                sentences.append("To make it better, the main problems in the review should be fixed.")
            if neutral:
                sentences.append(self._neutral_sentence(neutral))
            return " ".join(sentences)

        # NEUTRAL
        sentences.append("The overall mood is neutral.")
        sentences.append("The review has no strong positive or negative feeling.")
        if neutral:
            if len(neutral) == 1:
                sentences.append(
                    f"It mentions the {neutral[0]} without a clear like or dislike.")
            else:
                sentences.append(
                    f"It mentions the {self._join_words(neutral)} without a clear like or dislike.")
        if liked and disliked:
            sentences.append(
                f"It has a small positive part about the {self._join_words(liked)} and a small "
                f"negative part about the {self._join_words(disliked)}.")
        sentences.append("No clear improvement can be suggested from this review alone.")
        return " ".join(sentences)

    def _build_recommendations(self, likes, neutrals, dislikes, verdict):
        recs = []
        if dislikes:
            names = [d["aspect"] for d in dislikes]
            recs.append({"type": "fix", "tag": "Fix / Upgrade", "color": "#ef4444",
                         "action": f"Upgrade {', '.join(names[:2])} to reduce return rate."})
        if neutrals:
            names = [n["aspect"] for n in neutrals]
            recs.append({"type": "optimize", "tag": "Optimize", "color": "#f59e0b",
                         "action": f"Enhance {', '.join(names[:2])} to turn average ratings into 5 stars."})
        if likes:
            names = [l["aspect"] for l in likes]
            recs.append({"type": "promote", "tag": "Marketing", "color": "#10b981",
                         "action": f"Highlight {', '.join(names[:2])} in ad headlines and product listing."})
        if not recs:
            if verdict == POS:
                recs.append({"type": "promote", "tag": "Testimonial", "color": "#10b981",
                             "action": "Use as customer social proof."})
            elif verdict == NEG:
                recs.append({"type": "fix", "tag": "Customer Care", "color": "#ef4444",
                             "action": "Reach out directly to resolve customer issue."})
            else:
                recs.append({"type": "info", "tag": "Feedback", "color": "#38bdf8",
                             "action": "Request more specific details from user."})
        return recs


def speech_feature_name(name):
    """Natural word for a feature name in overview speech."""
    if name in SPEECH_NAMES:
        return SPEECH_NAMES[name]
    return " ".join(w if (len(w) > 1 and w.isupper()) else w.lower()
                    for w in str(name).split(" "))


def speech_join(names):
    names = [str(n) for n in names if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + " and " + names[-1]


def _counted_feature_phrase(top_items, unit_singular, unit_plural, limit=3):
    parts = []
    for aspect, count in (top_items or [])[:limit]:
        word = unit_singular if count == 1 else unit_plural
        parts.append(f"the {speech_feature_name(aspect)} ({count} {word})")
    return speech_join(parts)


def _singular_noun(noun):
    """Best-effort singular form for a small set of nouns."""
    if noun.endswith("ies"):
        return noun[:-3] + "y"
    if noun.endswith("s") and not noun.endswith("ss"):
        return noun[:-1]
    return noun


def build_improvement_speech(top_dislikes, top_neutrals, top_likes, uns_count=0, noun="reviews", count=None):
    """Detailed what-to-improve text for a batch or a saved report."""
    if count == 1:
        noun = _singular_noun(noun)
    det = "this" if count == 1 else "these"
    sentences = []
    if top_dislikes:
        problems = _counted_feature_phrase(top_dislikes, "mention", "mentions", 3)
        sentences.append(f"Across all {noun}, the main problems are {problems}.")
        fix = speech_join([speech_feature_name(a) for a, _ in top_dislikes[:3]])
        sentences.append(f"To improve, focus on the {fix} first.")
        if top_neutrals:
            nt = [speech_feature_name(a) for a, _ in top_neutrals[:2]]
            verb = "are" if len(nt) > 1 else "is"
            sentences.append(
                f"The {speech_join(nt)} {verb} also mentioned without a clear feeling, so it is worth a closer look.")
    elif top_likes:
        sentences.append(f"No clear complaints appear in {det} {noun}. The mood is mostly positive.")
        best = speech_join([speech_feature_name(a) for a, _ in top_likes[:3]])
        sentences.append(f"The top strong points are the {best}.")
        keep = speech_join([speech_feature_name(a) for a, _ in top_likes[:2]])
        sentences.append(f"To keep customers happy, keep highlighting the {keep}.")
        if top_neutrals:
            nt = [speech_feature_name(a) for a, _ in top_neutrals[:2]]
            verb = "are" if len(nt) > 1 else "is"
            sentences.append(
                f"The {speech_join(nt)} {verb} mentioned without a clear feeling. Ask customers for more details about it.")
    else:
        sentences.append(f"No clear complaints appear in {det} {noun}.")
        if top_neutrals:
            nt = [speech_feature_name(a) for a, _ in top_neutrals[:2]]
            verb = "are" if len(nt) > 1 else "is"
            sentences.append(
                f"The {speech_join(nt)} {verb} mentioned without a clear feeling, so it is worth a closer look.")
        sentences.append("The reviews do not give a clear improvement point.")
    if uns_count:
        if uns_count == 1:
            sentences.append("1 review was not in English and was left out of the improvement list.")
        else:
            sentences.append(
                f"{uns_count} reviews were not in English and were left out of the improvement list.")
    return " ".join(sentences)


def build_overview_speech(total, pos, mix, neu, neg, uns,
                         top_likes, top_dislikes, top_neutrals,
                         improvement_summary=None, noun="reviews"):
    """Full verdict speech for a whole batch or a whole saved report.

    It explains the overall mood, the counts, the main good points,
    the main bad points, and what can be improved.
    """
    total = int(total or 0)
    if total <= 0:
        return "There are no entries to summarize yet."
    if total == 1:
        noun = _singular_noun(noun)
    det = "this" if total == 1 else "these"

    def pct(n):
        return f"{n / total * 100:.1f}%"

    supported = max(1, total - uns)
    # Overall mood: the largest group decides. A near tie is called mixed.
    counts = [("negative", neg), ("neutral", neu), ("mixed", mix), ("positive", pos)]
    best_name, best_n = max(counts, key=lambda x: x[1])
    tie = sum(1 for _, n in counts if n == best_n) > 1
    if tie or best_n / supported < 0.45:
        mood = "mixed"
    elif best_n / supported >= 0.85:
        mood = best_name
    else:
        mood = "mostly " + best_name

    mood_reasons = {
        "positive": "because positive reviews are the largest group and the good points are stronger than the complaints",
        "mostly positive": "because positive reviews are the largest group and the good points are stronger than the complaints",
        "negative": "because negative reviews are the largest group and the problems are stronger than the good points",
        "mostly negative": "because negative reviews are the largest group and the problems are stronger than the good points",
        "mixed": "because the reviews hold a mix of good points and bad points, without one side clearly winning",
        "neutral": "because most reviews have no strong positive or negative feeling",
        "mostly neutral": "because most reviews have no strong positive or negative feeling",
    }
    if total == 1:
        sentences = [f"The overall mood of this {noun} is {mood}, {mood_reasons[mood]}."]
    else:
        sentences = [f"The overall mood of these {total} {noun} is {mood}, {mood_reasons[mood]}."]
    parts = [f"{neg} negative ({pct(neg)})", f"{neu} neutral ({pct(neu)})",
             f"{mix} mixed ({pct(mix)})", f"{pos} positive ({pct(pos)})"]
    if uns:
        parts.append(f"{uns} not English ({pct(uns)})")
    sentences.append(f"Out of {total} {noun}: " + ", ".join(parts[:-1]) + " and " + parts[-1] + ".")

    if top_likes:
        good = _counted_feature_phrase(top_likes, "praise", "praises", 3)
        sentences.append(f"The main good points are {good}.")
    else:
        sentences.append(f"No clear good points are named in {det} {noun}.")

    if top_dislikes:
        bad = _counted_feature_phrase(top_dislikes, "complaint", "complaints", 3)
        sentences.append(f"The main bad points are {bad}.")
    else:
        sentences.append(f"There are no clear complaints in {det} {noun}.")

    if not improvement_summary:
        improvement_summary = build_improvement_speech(
            top_dislikes, top_neutrals, top_likes, uns, noun, count=total)
    sentences.append(improvement_summary)
    return " ".join(sentences)


_BRAIN = None


def get_brain(vader_lexicon=None):
    """Return the shared MoodBrain. The word lists load only once."""
    global _BRAIN
    if _BRAIN is None:
        _BRAIN = MoodBrain(vader_lexicon=vader_lexicon)
    elif vader_lexicon and len(_BRAIN.lexicon) < 5000:
        _BRAIN = MoodBrain(vader_lexicon=vader_lexicon)
    return _BRAIN
