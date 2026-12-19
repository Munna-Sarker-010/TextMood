"""
Word lists, phrases and grammar helpers for the TextMood mood engine.
English only. Works fully offline.
"""

import os


def _w(text):
    return set(text.split())


# ----------------------------------------------------------
# 1. GRADED SENTIMENT WORDS
# ----------------------------------------------------------
POSITIVE_STRONG = _w("""
amazing awesome excellent outstanding fantastic incredible wonderful flawless perfect superb brilliant
phenomenal extraordinary magnificent marvelous marvellous splendid exceptional impeccable best love loved
adore adored masterpiece divine heavenly gorgeous stunning breathtaking unforgettable remarkable stellar
spectacular fabulous terrific ultimate supreme unbeatable glorious blissful euphoric delighted thrilled
overjoyed ecstatic elated priceless admirable praiseworthy commendable top-notch world-class first-class
first-rate high-end luxurious ravishing sublime idyllic angelic dreamy
""")

POSITIVE_MEDIUM = _w("""
great good nice happy glad pleased satisfied satisfying enjoyable enjoy enjoyed enjoying fun funny lovely
beautiful pretty attractive charming cool neat impressive solid strong reliable dependable trustworthy
durable sturdy robust fast quick rapid speedy smooth seamless convenient easy simple handy practical
useful helpful friendly kind polite professional clean fresh crisp sharp bright clear vivid vibrant rich
stable consistent accurate precise responsive efficient effective productive powerful capable comfortable
comfy cozy soft gentle calm peaceful relaxing soothing refreshing spacious generous affordable reasonable
worth worthy valuable premium elegant sleek stylish classy modern trendy fashionable polished organized
tidy warm welcoming pleasant sweet cheerful optimistic hopeful encouraging caring supportive delightful
gratifying rewarding energizing uplifting inspiring motivating empowering liberating blessed grateful
thankful serene tranquil content confident safe secure honest loyal faithful genuine authentic quality
liked like likes
""")

POSITIVE_MILD = _w("""
satisfactory works working usable readable workable alright ok okay fine
""")

NEGATIVE_STRONG = _w("""
worst terrible horrible horrific awful atrocious abysmal appalling dreadful disgusting gross revolting
pathetic useless worthless garbage trash rubbish junk crap scam fraud fake counterfeit disaster nightmare
catastrophe unbearable intolerable unacceptable infuriating outrageous hate hated hateful despise despised
loathe loathed defective broken dead wasted ripped cheated robbed betrayed heartbroken devastated miserable
depressed hopeless helpless desperate tragic catastrophic monstrous vile nasty filthy poisonous toxic
lethal dangerous furious enraged livid
""")

NEGATIVE_MEDIUM = _w("""
bad poor weak cheap flimsy fragile brittle faulty unreliable inconsistent unstable buggy glitchy laggy
sluggish slow delayed late unresponsive frozen stuck crashes crashed crashing freeze freezes failing
failed fail fails error problem problems issue issues trouble annoying irritating frustrating disappointed
disappointing dissatisfied unhappy upset sad angry mad annoyed frustrated uncomfortable inconvenient
troublesome complicated confusing difficult hard clumsy awkward bulky heavy cramped tight missing
incomplete wrong incorrect damaged cracked scratched dented bent warped loose wobbly shaky uneven leaky
smelly stinky dirty dusty stained greasy oily soggy dry tough chewy bland tasteless watery burnt stale
rotten spoiled sour overpriced pricey costly steep ridiculous overcharged rude unprofessional unhelpful
careless unfriendly hostile arrogant lazy ignored neglected spam empty cancelled refused denied rejected
risky unsafe insecure stressed stressful anxious worried worry afraid scared frightened panic scared
lonely tired exhausted drained sick ill pain painful hurt suffering struggling struggle crying regret
complained complaint faulty wonky crappy shoddy
""")

NEGATIVE_MILD = _w("""
meh eh mediocre subpar lacking lacks limited forgettable questionable doubtful suspicious boring bored
dull pointless meaningless overrated slowish so-so
""")

POSITIVE_WORDS = {}
for _wds, _val in ((POSITIVE_MILD, 0.35), (POSITIVE_MEDIUM, 0.65), (POSITIVE_STRONG, 0.95)):
    for _word in _wds:
        POSITIVE_WORDS[_word] = max(POSITIVE_WORDS.get(_word, 0.0), _val)
POSITIVE_WORDS.update({
    "ok": 0.12, "okay": 0.12, "fine": 0.12, "alright": 0.12,
    "like": 0.55, "liked": 0.55, "likes": 0.55,
    "enjoy": 0.6, "enjoyed": 0.6, "enjoying": 0.6,
    "good": 0.6, "nice": 0.55, "happy": 0.7, "glad": 0.65, "pleased": 0.65,
    "satisfied": 0.7, "great": 0.75, "awesome": 0.9, "excellent": 0.9,
    "best": 0.95, "love": 0.9, "loved": 0.9, "perfect": 0.9,
    # Food, vegetables and everyday product words
    "tasty": 0.65, "yummy": 0.7, "delicious": 0.8, "flavorful": 0.65, "flavourful": 0.65,
    "juicy": 0.6, "crispy": 0.6, "crunchy": 0.55, "creamy": 0.6, "fragrant": 0.6,
    "aromatic": 0.55, "savory": 0.6, "savoury": 0.6, "tender": 0.55, "ripe": 0.5,
    "colorful": 0.55, "colourful": 0.55, "fluffy": 0.55, "glossy": 0.45, "shiny": 0.45,
})

NEGATIVE_WORDS = {}
for _wds, _val in ((NEGATIVE_MILD, 0.35), (NEGATIVE_MEDIUM, 0.65), (NEGATIVE_STRONG, 0.95)):
    for _word in _wds:
        NEGATIVE_WORDS[_word] = max(NEGATIVE_WORDS.get(_word, 0.0), _val)
NEGATIVE_WORDS.update({
    "bad": 0.65, "poor": 0.65, "worst": 0.95, "hate": 0.95, "hated": 0.95,
    "slow": 0.55, "late": 0.55, "delay": 0.45, "delayed": 0.5,
    "expensive": 0.5, "cheap": 0.4, "issue": 0.45, "problem": 0.5,
    "tired": 0.45, "sad": 0.6, "angry": 0.7, "mad": 0.65, "upset": 0.6,
    "hurt": 0.55, "pain": 0.6, "sorry": 0.35, "broken": 0.8, "useless": 0.9,
    "disappointed": 0.7, "disappointing": 0.7, "waste": 0.8,
    "blurry": 0.6, "blurred": 0.55, "grainy": 0.5, "pixelated": 0.55,
    "noisy": 0.5, "expired": 0.6, "leaking": 0.6, "leak": 0.5, "leaked": 0.55,
    "melted": 0.5, "crushed": 0.55, "torn": 0.5, "unripe": 0.45, "overripe": 0.5,
    "wilted": 0.5, "withered": 0.5, "bruised": 0.45, "moldy": 0.6, "mouldy": 0.6,
    "runny": 0.45, "cold": 0.4, "undercooked": 0.55, "overcooked": 0.5,
    "smashed": 0.55, "squished": 0.5, "faded": 0.5, "uneven": 0.45,
    "sticky": 0.5, "sleepy": 0.45, "drowsy": 0.45, "dizzy": 0.45,
    "nauseous": 0.55, "nausea": 0.5, "itchy": 0.45, "rash": 0.45,
})

# ----------------------------------------------------------
# 2. PHRASES AND IDIOMS (matched first, longest phrase wins)
# ----------------------------------------------------------
POSITIVE_PHRASES = {
    "what a day to live in": 0.75, "what a day to be alive": 0.8, "what a day to live": 0.75,
    "what a day": 0.55, "what a beautiful day": 0.8, "what a lovely day": 0.8,
    "what a great day": 0.85, "what a wonderful day": 0.85, "what a time to be alive": 0.8,
    "what a beautiful morning": 0.75, "what a lovely morning": 0.7, "what a morning": 0.45,
    "glad to be alive": 0.8, "blessed to be alive": 0.8, "happy to be alive": 0.8,
    "best day ever": 0.95, "having a great day": 0.8, "having a good day": 0.65,
    "worth every penny": 0.95, "worth the money": 0.8, "worth every taka": 0.9,
    "value for money": 0.8, "best value": 0.7, "worth it": 0.7, "well worth": 0.7,
    "money well spent": 0.85, "bang for the buck": 0.8, "cheap and good": 0.65,
    "cheap and best": 0.75, "value for the price": 0.65, "great value": 0.65,
    "good value": 0.5, "pocket friendly": 0.5, "budget friendly": 0.5,
    "top notch": 0.85, "five star": 0.8, "5 star": 0.8, "5-star": 0.8,
    "10/10": 0.9, "10 out of 10": 0.9, "9/10": 0.75, "8/10": 0.6, "100/100": 0.9,
    "highly recommend": 0.9, "strongly recommend": 0.9, "would recommend": 0.75,
    "will recommend": 0.75, "recommend it": 0.75, "recommend this": 0.75,
    "can recommend": 0.7, "must buy": 0.8, "must have": 0.75, "must-have": 0.75,
    "best purchase": 0.9, "best buy": 0.85, "best product": 0.85, "best phone": 0.85,
    "best ever": 0.9, "best in class": 0.85, "best in the market": 0.85,
    "second to none": 0.85, "exceeded my expectations": 0.9, "exceeded expectations": 0.9,
    "better than expected": 0.8, "more than expected": 0.65, "blown away": 0.9,
    "pleasantly surprised": 0.7, "works like a charm": 0.85, "works perfectly": 0.85,
    "works great": 0.8, "works fine": 0.5, "works well": 0.65, "worked perfectly": 0.85,
    "no complaints": 0.55, "no complaint": 0.55, "no issues": 0.5, "no issue": 0.5,
    "no problem": 0.45, "no problems": 0.5, "zero complaints": 0.6,
    "not a single problem": 0.6, "not a single issue": 0.6,
    "can't complain": 0.5, "cannot complain": 0.5, "can't go wrong": 0.75,
    "cannot go wrong": 0.75, "nothing to complain": 0.5,
    "happy with": 0.55, "satisfied with": 0.55, "pleased with": 0.55,
    "impressed with": 0.65, "impressed by": 0.65,
    "love it": 0.85, "loved it": 0.85, "loving it": 0.8, "i love": 0.85,
    "i loved": 0.85, "in love with": 0.85, "fell in love": 0.85,
    "great job": 0.7, "good job": 0.6, "well done": 0.6, "keep it up": 0.55,
    "hats off": 0.75, "kudos": 0.65, "life saver": 0.85, "lifesaver": 0.85,
    "game changer": 0.8, "game-changer": 0.8, "on point": 0.65,
    "made my day": 0.8, "dream come true": 0.85, "over the moon": 0.9,
    "on cloud nine": 0.9, "overwhelmed with joy": 0.85, "peace of mind": 0.65,
    "at ease": 0.55, "stress free": 0.6, "stress-free": 0.6, "what a relief": 0.6,
    "thank god": 0.5, "thank goodness": 0.5, "thank you": 0.35, "thanks a lot": 0.4,
    "much appreciated": 0.5, "appreciate it": 0.45,
    "not bad at all": 0.5, "not half bad": 0.45, "not bad": 0.35,
    "better late than never": 0.3, "not disappointed": 0.35, "never disappointed": 0.55,
    "never fails": 0.55, "never let me down": 0.6,
    "looks premium": 0.5, "feels premium": 0.5, "feels good": 0.55, "feels great": 0.65,
    "so good": 0.65, "so happy": 0.7, "so excited": 0.7, "can't wait": 0.55,
    "cannot wait": 0.55, "looking forward": 0.45, "long lasting": 0.6,
    "user friendly": 0.6, "user-friendly": 0.6, "easy to use": 0.55,
    "easy to carry": 0.45, "easy on the eyes": 0.65,
    "lasts all day long": 0.8, "lasts all day": 0.75, "all day battery": 0.7,
    "lasts long": 0.6, "last long": 0.55, "lasts forever": 0.65, "holds charge": 0.55,
    "well packed": 0.6, "well-packed": 0.6, "well cooked": 0.6, "well-cooked": 0.6,
    "fresh and tasty": 0.75, "good condition": 0.55, "perfect condition": 0.7,
    "loud and clear": 0.65, "back pain is gone": 0.7, "pain is gone": 0.6,
    "no white cast": 0.55, "cough is gone": 0.65, "cough gone": 0.6,
    "fever is gone": 0.65, "headache is gone": 0.65, "rash is gone": 0.6,
    # Comparisons and expectations
    "better than the old one": 0.6, "better than before": 0.6,
    "better than my old": 0.6, "better than the previous": 0.6,
    "better than the old version": 0.6, "much better than": 0.7,
    "way better than": 0.7, "far better than": 0.7, "better than": 0.4,
    "met my expectations": 0.7, "meets expectations": 0.6,
    "lived up to my expectations": 0.75, "lives up to expectations": 0.65,
    "as good as new": 0.6, "as good as before": 0.45,
    "treatment worked": 0.65, "treatment helped": 0.6,
}

NEGATIVE_PHRASES = {
    "waste of my money": -0.9, "waste of money": -0.9, "waste of time": -0.85,
    "waste of taka": -0.8, "total waste": -0.85, "complete waste": -0.85,
    "pure waste": -0.85, "money waste": -0.8, "taka waste": -0.7,
    "not worth the money": -0.8, "not worth the price": -0.75,
    "not worth buying": -0.8, "not worth it": -0.7, "not worth at all": -0.75,
    "not worth": -0.65, "not value for money": -0.7,
    "the price is high": -0.45, "price is high": -0.45, "prices are high": -0.45,
    "too high": -0.45, "too expensive": -0.55, "too pricey": -0.55, "too costly": -0.55,
    "over priced": -0.6, "rip off": -0.8, "cheated me": -0.8,
    "do not buy": -0.85, "don't buy": -0.85, "dont buy": -0.85, "never buy": -0.85,
    "never buying": -0.8, "never buy again": -0.85, "won't buy again": -0.85,
    "will not buy again": -0.85, "avoid this": -0.8, "stay away": -0.8,
    "do not recommend": -0.8, "don't recommend": -0.8, "dont recommend": -0.8,
    "not recommend": -0.75, "not recommended": -0.75, "would not recommend": -0.85,
    "won't recommend": -0.85, "never again": -0.65,
    "worst purchase": -0.95, "worst product": -0.95, "worst experience": -0.95,
    "worst ever": -0.95, "worse than expected": -0.75, "below expectations": -0.6,
    "below my expectations": -0.65, "not as described": -0.75, "not as expected": -0.7,
    "not what i expected": -0.65, "not up to the mark": -0.65, "not up to mark": -0.6,
    "not good at all": -0.7, "not good enough": -0.55, "not good": -0.6,
    "not great": -0.55, "not nice": -0.5, "not satisfied": -0.65, "not happy": -0.65,
    "not useful": -0.6, "not helpful": -0.6, "not comfortable": -0.55,
    "not working": -0.75, "doesn't work": -0.75, "does not work": -0.75,
    "dont work": -0.75, "didn't work": -0.7, "did not work": -0.7,
    "stopped working": -0.85, "stopped charging": -0.8, "not charging": -0.7,
    "no longer works": -0.8, "no use": -0.7, "of no use": -0.7,
    "broke after": -0.85, "broken after": -0.85, "fell apart": -0.8,
    "falling apart": -0.75, "came broken": -0.85, "arrived broken": -0.85,
    "arrived damaged": -0.8, "came damaged": -0.8, "dead on arrival": -0.95,
    "poor quality": -0.75, "bad quality": -0.75, "low quality": -0.7,
    "cheap quality": -0.7, "cheap material": -0.65, "very poor": -0.8,
    "poorly made": -0.75, "badly made": -0.75, "not durable": -0.55,
    "returned it": -0.55, "returning it": -0.55, "want a refund": -0.65,
    "want refund": -0.65, "asked for refund": -0.6, "need refund": -0.6,
    "fake product": -0.9, "fake item": -0.9, "low copy": -0.6, "first copy": -0.7,
    "missing parts": -0.65, "wrong item": -0.7, "wrong product": -0.75,
    "wrong size": -0.55, "wrong color": -0.5,
    "late delivery": -0.65, "delayed delivery": -0.65, "very late": -0.6,
    "too late": -0.55, "took too long": -0.55, "takes too long": -0.55,
    "so slow": -0.55, "too slow": -0.6, "not delivered": -0.75,
    "never arrived": -0.8, "never received": -0.8, "no response": -0.65,
    "no reply": -0.65, "bad service": -0.75, "bad support": -0.75,
    "poor service": -0.75, "poor support": -0.75, "rude staff": -0.75,
    "rude behavior": -0.7, "rude behaviour": -0.7, "bad experience": -0.75,
    "poor experience": -0.75, "horrible experience": -0.9, "terrible experience": -0.9,
    "very bad": -0.8, "very disappointing": -0.8, "most disappointing": -0.85,
    "could've been better": -0.45, "could have been better": -0.45,
    "could be better": -0.42, "can be better": -0.4, "should be better": -0.42,
    "needs improvement": -0.45, "need improvement": -0.45, "needs to improve": -0.45,
    "could improve": -0.35, "falls short": -0.5, "let down": -0.55,
    "let me down": -0.55, "let us down": -0.55, "fed up": -0.7, "sick of": -0.7,
    "tired of": -0.6, "had enough": -0.65, "done with": -0.5,
    "not even close": -0.5, "hate it": -0.9, "hated it": -0.9,
    "dislike it": -0.7, "dislike this": -0.7, "big mistake": -0.7,
    "bad decision": -0.6, "regret buying this": -0.85, "regret buying": -0.85,
    "my mistake": -0.45,
    # Battery drain, usability and food condition phrases
    "dies too fast": -0.85, "dies fast": -0.8, "dies quickly": -0.8,
    "drains too fast": -0.85, "drains fast": -0.8, "drains so fast": -0.85,
    "drains quickly": -0.8, "battery drains": -0.5, "battery dies": -0.6,
    "loses charge": -0.6, "loses charge fast": -0.8,
    "doesn't last long": -0.75, "does not last long": -0.75, "dont last long": -0.75,
    "doesn't last": -0.7, "does not last": -0.7, "not last long": -0.65,
    "hard to use": -0.6, "difficult to use": -0.65, "not easy to use": -0.65,
    "hard to operate": -0.6, "hard to clean": -0.55, "too small": -0.5,
    "too tight": -0.55, "too loose": -0.5, "too heavy": -0.55, "too noisy": -0.6,
    "nothing special": -0.12, "not fresh": -0.6, "smells bad": -0.65,
    "smelled bad": -0.65, "smell bad": -0.6, "bad smell": -0.65,
    "portion is small": -0.55, "portion was small": -0.55, "small portion": -0.55,
    "less quantity": -0.5, "low quantity": -0.5, "poor condition": -0.65,
    "bad condition": -0.65, "damaged packaging": -0.7, "bad packaging": -0.65,
    "leaking packet": -0.65, "packet was leaking": -0.65, "packet is leaking": -0.65,
    "came off": -0.6, "falls off": -0.55, "heats up": -0.55, "heat up": -0.5,
    "battery drains fast": -0.85, "battery drains so fast": -0.85,
    "battery drains too fast": -0.85, "battery drains quickly": -0.85,
    "battery drains very fast": -0.85, "battery drains really fast": -0.85,
    "battery dies fast": -0.8, "battery dies too fast": -0.85,
    "battery dies very fast": -0.85, "battery dies really fast": -0.85,
    "drains very fast": -0.85, "drains really fast": -0.85,
    "dies very fast": -0.85, "dies really fast": -0.85,
    "drains battery": -0.7, "drain battery": -0.7, "draining battery": -0.7,
    "battery drain": -0.6,
    "battery loses charge": -0.65,
    "too loud": -0.55, "very loud": -0.55, "so loud": -0.55, "really loud": -0.55,
    "loud noise": -0.55, "loud noises": -0.55,
    "never replies": -0.6, "never reply": -0.6,
    "does not reply": -0.6, "did not reply": -0.6, "no one replied": -0.6,
    "white cast": -0.45, "made my hair dry": -0.6,
    # Comparisons and expectations
    "worse than the old one": -0.65, "worse than before": -0.65,
    "worse than my old": -0.65, "worse than the previous": -0.65,
    "worse than the old version": -0.65, "much worse than": -0.7,
    "way worse than": -0.7, "worse than": -0.45,
    "expected more": -0.55, "expected better": -0.6, "i expected more": -0.6,
    "expected it to be better": -0.6, "never good": -0.55, "never great": -0.5,
    "not as good as expected": -0.65, "not as good as before": -0.6,
    # Mild size, noise and battery complaints
    "a bit small": -0.35, "a little small": -0.35, "a bit noisy": -0.3,
    "a little noisy": -0.3, "a bit short": -0.3, "a little short": -0.3,
}

PHRASE_LIST = []
for _phrase, _weight in list(POSITIVE_PHRASES.items()) + list(NEGATIVE_PHRASES.items()):
    PHRASE_LIST.append((_phrase.lower(), _weight))
PHRASE_LIST.sort(key=lambda item: len(item[0]), reverse=True)

# ----------------------------------------------------------
# 3. NEGATION, INTENSIFIERS AND DIMINISHERS
# ----------------------------------------------------------
NEGATORS = _w("""
not no never none nothing nobody nowhere neither nor cannot without hardly barely scarcely seldom rarely
lack lacks lacking
don't don't doesn't didn't isn't aren't wasn't weren't haven't hasn't hadn't shouldn't wouldn't
couldn't mustn't ain't needn't mightn't
dont doesnt didnt isnt arent wasnt werent havent hasnt hadnt shouldnt wouldnt couldnt mustnt aint
""")

INTENSIFIERS = {
    "very": 1.35, "really": 1.3, "extremely": 1.6, "super": 1.4, "so": 1.25,
    "totally": 1.4, "absolutely": 1.5, "completely": 1.45, "utterly": 1.55,
    "incredibly": 1.5, "amazingly": 1.4, "insanely": 1.45, "seriously": 1.3,
    "truly": 1.3, "deeply": 1.3, "highly": 1.4, "too": 1.25, "quite": 1.15,
    "pretty": 1.1, "rather": 1.1, "way": 1.3, "damn": 1.3, "freaking": 1.4,
    "fucking": 1.5, "hella": 1.5, "such": 1.15, "much": 1.15, "more": 1.1,
}

DIMINISHERS = {
    "slightly": 0.55, "somewhat": 0.6, "kinda": 0.65, "fairly": 0.8,
    "moderately": 0.7, "mildly": 0.6, "little": 0.6, "bit": 0.6, "sort": 0.7,
    "kind": 0.7,
}

NEUTRAL_MODIFIERS = _w("""
average mediocre passable so-so soso ordinary moderate standard tolerable subpar middle
medium middling fair plain basic normal usual regular typical
""")

CONTRAST_CONNECTORS = ("but", "however", "yet", "whereas", "while", "except")
CONCESSION_CONNECTORS = ("although", "though", "even though")

# ----------------------------------------------------------
# 4. COMMON ENGLISH WORDS (for the language check)
# ----------------------------------------------------------
ENGLISH_COMMON = _w("""
the a an and or but if of to in on at by for with from as is am are was were be been being have has
had do does did will would can could should shall may might must i me my mine we us our you your he
she it its they them their this that these those there here not no yes so very too just than then
when where who what which how why all any some more most other into out up down over under again also
only own same such both each few many much about after before between during through because while
one two three first second next last think know like want need get got make made go went see saw say
said tell told give gave take took come came look looks feel feels felt seem seems work works working
buy bought use used using try tried really still even well good bad nice great
""")

# ----------------------------------------------------------
# 5. EMOTION WORD LISTS
# ----------------------------------------------------------
EMOTION_LEXICONS = {
    "Joy": _w("""
    happy happiness joy joyful joyfully glad delighted delightful cheerful cheery merry jolly blissful
    ecstatic elated euphoric thrilled overjoyed love loved loving adore adored enjoy enjoyed enjoying fun
    funny laugh laughing smile smiling grin grinning celebrate celebration party blessed lucky grateful
    thankful wonderful amazing awesome fantastic great good excellent perfect beautiful lovely gorgeous
    stunning yay woohoo content pleased satisfied upbeat positive optimistic sunny
    """),
    "Peace": _w("""
    peace peaceful calm calming calmness relaxed relaxing relax chill chilled serene serenity tranquil quiet
    restful rested gentle soft smooth easy comfortable comfort cozy content contentment fine balanced
    stable steady secure safe carefree effortless simple natural mellow soothing unwind unwinding fresh
    clean clear spacious pleasant
    """),
    "Trust": _w("""
    trust trusted trusting trustworthy reliable reliability dependable safe secure security honest honesty
    loyal loyalty faithful confident confidence certain sure solid strong stable consistent genuine
    authentic transparent fair responsible professional quality premium durable long-lasting guarantee
    guaranteed promised recommend recommended recommends recommendation verified legit worthy
    """),
    "Anticipation": _w("""
    hope hopeful hoping eager eagerly excited excitement exciting ready planning plan anticipate anticipation
    curious interested interesting opportunity tomorrow soon upcoming potential promise promising dream wish
    wishing wanting counting
    """),
    "Surprise": _w("""
    surprise surprised surprising surprisingly shock shocked shocking amaze amazed amazing astonishing
    astonished stunned unexpected unexpectedly sudden suddenly wow whoa unbelievable incredible impressive
    impressed remarkable extraordinary mind-blowing jaw-dropping
    """),
    "Sadness": _w("""
    sad sadness unhappy depressed depressing depression cry crying cried tears tearful sorrow sorrowful
    grief grieving mourning lonely loneliness alone miss missed missing hurt hurts hurting heartbroken
    heartbreak pain painful ache aching exhausted tired drained empty hopeless helpless gloomy gloom loss
    lost disappointed disappointing disappointment regret regretting unfortunate upset down low blue broken
    miserable downhearted discouraged demotivated unmotivated devastated despair desperate sigh sighs
    """),
    "Anger": _w("""
    angry anger mad furious fury rage raging enraged irate livid outraged outrage hate hated hating hateful
    resent resentment irritated irritating irritation annoyed annoying annoyance frustrated frustrating
    frustration unfair insult insulted insulting disrespect disrespectful rude arrogant offensive offended
    disgusting disgusted gross terrible horrible awful worst scam cheated lie lied lying liar betray
    betrayed stupid idiot idiotic ridiculous absurd unacceptable outrageous pathetic garbage trash useless
    worthless disaster nightmare
    """),
    "Fear": _w("""
    fear afraid scared frightened scary terrifying terror panic panicked panicking worry worried worrying
    anxious anxiety nervous nervousness dread dreading threat danger dangerous unsafe insecure stress
    stressed stressful overwhelmed overwhelming pressure pressured tense tension uneasy restless hesitant
    hesitating doubt doubtful uncertain suspicious paranoid emergency urgent
    """),
}

EMOTION_POSITIVE = {"Joy", "Peace", "Trust", "Anticipation", "Surprise"}

# ----------------------------------------------------------
# 6. TOPIC / THEME WORDS
# ----------------------------------------------------------
THEME_INDICATORS = {
    "Nature & Daily Mood": _w("""
    day today morning evening night sun sunny rain weather sky walk nature outside garden flower coffee tea
    weekend life feeling feels mood alive living beautiful fresh breeze park tree trees sunset sunrise
    """),
    "Work & Career": _w("""
    work job career office boss manager colleague colleagues coworker team meeting deadline project client
    clients salary promotion company business email report presentation task tasks interview resign
    overtime shift workplace employee staff
    """),
    "Health & Wellbeing": _w("""
    health healthy sick doctor hospital pain sleep sleeping insomnia gym workout exercise body tired energy
    mental therapy medicine pill pills diet eating food appetite fitness weight illness disease recovery
    """),
    "Relationships & Social": _w("""
    friend friends friendship family mom dad mother father sister brother partner husband wife relationship
    love loved talk chat conversation together people community social cousin uncle aunt neighbor
    """),
    "Customer & Product Experience": _w("""
    product item order shipping delivery app website software device phone mobile smartphone laptop computer
    battery camera price quality support service store shop seller buy bought purchase refund customer
    review parcel courier package warranty charger screen display speaker headphone earbuds keyboard mouse
    watch bag shoes shirt dress food restaurant hotel room booking flight ticket
    """),
    "Study & Learning": _w("""
    study exam test class course teacher student school college university homework assignment result grade
    degree lesson lecture
    """),
}

# ----------------------------------------------------------
# 7. EMOJI MOOD SCORES
# ----------------------------------------------------------
EMOJI_WEIGHTS = {
    "\U0001F60D": 0.85, "\U0001F618": 0.8, "\u2764": 0.8, "\U0001F60A": 0.7,
    "\U0001F601": 0.7, "\U0001F44D": 0.7, "\U0001F525": 0.65, "\U0001F4AF": 0.8,
    "\u2728": 0.6, "\U0001F389": 0.7, "\U0001F602": 0.55, "\U0001F923": 0.55,
    "\U0001F603": 0.6, "\U0001F600": 0.55, "\U0001F642": 0.4, "\u263A": 0.45,
    "\U0001F60E": 0.55, "\U0001F44C": 0.55, "\U0001F4AA": 0.5, "\U0001F64F": 0.4,
    "\U0001F64C": 0.55, "\U0001F917": 0.45, "\U0001F970": 0.7, "\U0001F929": 0.75,
    "\U0001F622": -0.65, "\U0001F62D": -0.75, "\U0001F621": -0.8, "\U0001F620": -0.75,
    "\U0001F92C": -0.9, "\U0001F61E": -0.55, "\U0001F614": -0.5, "\U0001F61F": -0.5,
    "\U0001F615": -0.35, "\U0001F641": -0.45, "\u2639": -0.5, "\U0001F629": -0.6,
    "\U0001F62B": -0.6, "\U0001F62A": -0.45, "\U0001F625": -0.5, "\U0001F624": -0.55,
    "\U0001F631": -0.5, "\U0001F628": -0.5, "\U0001F630": -0.5, "\U0001F917": 0.45,
    "\U0001F44E": -0.75, "\U0001F494": -0.8, "\U0001F92E": -0.85, "\U0001F922": -0.7,
    "\U0001F611": -0.35, "\U0001F612": -0.4, "\U0001F644": -0.4, "\U0001F971": -0.3,
    "\U0001F610": -0.15, "\U0001F62C": -0.3, "\U0001F605": 0.1,
}

# ----------------------------------------------------------
# 8. ROMANIZED BANGLA WORDS (to say "English only")
# ----------------------------------------------------------
BANGLISH_WORDS = _w("""
ami amar amake amader apni apnar apnader tumi tomar tor tui tora ei oi eita oita eta ota ta ti gulo
khub onek beshi kom valo bhalo valobashi bhalobashi kharap kharab sundor shundor sondor daam taka poisa
keno kine kinlam kena diyeche diyechi peyechi pelam kore korlam korbo hocche holo hoyeche hobe ache chilo
nei nai ki kemon kemne darun osadharon ostad bekar bakwas faltu chhara ekdom pochonder pochondo
bhalobasha mone kintu abar shob sob prottek baje bajer bhai vai mama chacha khala nana dadi maa baba
kivabe keno kotha kothay bolo bolen bolbo shuno shunlam dekhi dekhe dekhechi dilam dilo nichen
nebo nite parbo parlam pari na vai sala harami kutta shala chagol gadha pagol
""")

# Words that should not become a feature on their own
COMMON_STOPWORDS = _w("""
this that there i we they he she you my your our is was are were be been being have has had do does
did a an the and but if or because as until while of at by for with about against between into through
during before after above below to from up down in out on off over under again all any both each few
more most other some such no nor not only own same so than too very can will just don should now
thing something anything nothing everything one way lot bit also really quite pretty much many
""")

# ----------------------------------------------------------
# 9. USER WORDS FILE (my_words.txt)
# ----------------------------------------------------------
CUSTOM_WORDS_FILE = "my_words.txt"


def load_custom_words(aspect_dict):
    """Read my_words.txt if it exists.
    GOOD: word
    BAD: word
    FEATURE: word = Label
    """
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in (here, os.getcwd()):
        path = os.path.join(folder, CUSTOM_WORDS_FILE)
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.split("#", 1)[0].strip()
                    if not line or ":" not in line:
                        continue
                    kind, rest = line.split(":", 1)
                    kind, rest = kind.strip().upper(), rest.strip()
                    if not rest:
                        continue
                    if kind == "GOOD":
                        POSITIVE_WORDS[rest.lower()] = 0.65
                    elif kind == "BAD":
                        NEGATIVE_WORDS[rest.lower()] = 0.65
                    elif kind == "FEATURE":
                        if "=" in rest:
                            word, label = rest.split("=", 1)
                            aspect_dict[word.strip().lower()] = label.strip()
                        else:
                            aspect_dict[rest.lower()] = rest
        except OSError:
            pass
        break

# Extra everyday words found by the large final test (Dec 2026)
POSITIVE_WORDS.update({
    "quiet": 0.4, "loud": 0.35, "big": 0.35, "large": 0.3,
})
NEGATIVE_WORDS.update({
    "dim": 0.45, "overheat": 0.55, "overheats": 0.6, "overheating": 0.6,
    "leaks": 0.6, "buffer": 0.45, "buffers": 0.5, "buffering": 0.5,
    "boring": 0.4, "bored": 0.35, "short": 0.3, "muddy": 0.45,
})
