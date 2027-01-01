"""English that espeak-ng misreads: homographs, and words with a wrong sound or stress.

espeak-ng picks the reading of a homograph from the word before it. So it
reads "to close the door" right, and "Close the door", "She read a book" and
"Excuse me" wrong. It also has a wrong sound in common words ("husband" with
[s], "coup" with [p]) and a wrong stress in others ("multiply", "trustee").

- :func:`respell_english` changes the text before espeak-ng reads it. It gives
  a homograph the spelling that espeak-ng reads in the right way ("cloze the
  door"). It does the same for the noises of ``en_noises.py``, and it changes
  no other word.
- :func:`correct_english` changes the phonemes after. No spelling moves a
  stress in espeak-ng, so ``en_words.tsv`` has the phonemes that
  espeak-ng gives for a word and the right ones, for ``en-us`` and for
  ``en-gb-x-rp``, with the dictionary entry of each. A reading that is not in
  the table is left alone. The voices ``en`` and ``en-gb`` get no correction of
  this kind: espeak-ng writes other phonemes for them, and the table has none.

Both keep to the phoneme inventory that espeak-ng voices were trained on. The
habits that espeak-ng has in every word of a kind stay as they are, for the
same reason: [z] in "Mike's", [d] in "faced".
"""
import bisect
import functools
import itertools
import re
from importlib import resources
from typing import Callable, Dict, List, Tuple, Union

from scriptconv_copyleft.espeak_corrections.en_noises import respell_noises

_THE = r"(?:the|an?|my|your|his|her|its|our|their|this|that|these|those)"
_OBJECT = (r"(?:the|an?|my|your|his|her|its|our|their|this|that|these|those|it|them|him|us|me|all|each|every|both|"
           r"some|any|one|two|three)\b")
_PRONOUN = r"(?:I|you|he|she|it|we|they|who)"
_BE = r"(?:am|are|is|was|were|be|been|being|['’](?:m|re|s))"
# The start of a clause, where a homograph with an object is an order: "Close the door", "please close it".
_ORDER = (r"((?:^|[.!?;:,\n(\"“]\s*|\b(?:please|then|and|or|just|also|always|never|now|not|let['’]?s|kindly|simply|"
          r"\w+n['’]t|first|next)\s+)[\"“'‘]?)")
# The noun and adjective words that a homograph follows when it is a noun: "an advocate".
_A = r"\b((?:an?|the|this|that|each|one|no|any|every|another|my|your|his|her|its|our|their|\w+['’]s)\s+(?:[\w-]+\s+)?)"
_ADVOCATE_KINDS = (r"(?:strong|vocal|tireless|passionate|leading|outspoken|staunch|fierce|great|best|patient|victims?|"
                   r"consumer|privacy|safety|health|rights|housing|education|legal|student|children['’]s|devil['’]s)")
_METAL = r"(?:mercury|zinc|arsenic|copper|cadmium|tin|iron|nickel|chromium|silver)"
_PERSON = (r"(?:people|father|mother|dad|mom|mum|parents?|grandfather|grandmother|grandparents?|uncle|aunt|brothers?|"
           r"sisters?|sons?|daughters?|husband|wife|friends?|boss|teacher|boys?|girls?|m[ae]n|wom[ae]n|kids?|children|"
           r"famil(?:y|ies)|dogs?|cats?|neighbou?rs?|there|always|never|also|really|once)")
# The words that start a sentence with a capital before the plain form or the participle of read.
_NO_NAME = (r"Please|Just|Now|Then|Next|First|Never|Always|Also|Maybe|Both|To|We|You|They|I|Having|Have|Do|Did|Can|Could|"
            r"Will|Would|Should|Must|May|Might|Let|And|Or|But|If|So|People|Children|Kindly|Only|Often|Sight|Beneath|Most|Many|"
            r"All|Few|Not|Don|Go|Carefully|Quickly|Slowly|Quietly|Aloud|Help|When|Who|What|How|Why|Where|Well|Be|Being|Been|"
            r"Was|Were|Is|Are|Has|Had|The|A|An|Women|Men|Someone|Everyone")
_HABIT = (r"(?:every|each|daily|weekly|always|often|usually|sometimes|regularly|frequently|mostly|normally|generally|"
          r"mornings|evenings|nights|weekends|to\s+(?:learn|relax|know|understand|find|fall)|whenever|before\s+bed|"
          r"for\s+(?:fun|pleasure|a\s+living)|now|if|when|tomorrow|tonight|will|"
          r"in\s+(?:the\s+)?(?:mornings?|evenings?|afternoons?|bed))")
_PAST_TIME = r"(?:yesterday|last\s+(?:night|week|month|year|summer|winter|spring|fall|autumn|time|\w+day)|ago|earlier\s+today)"
# After one of these the verb has its plain form: "did he read", "let her read".
_PLAIN_AFTER = frozenset("""do does did don't doesn't didn't can can't cannot could couldn't will won't would wouldn't
shall shan't should shouldn't may might must mustn't let make makes made help helps helped see sees saw hear hears heard
watch watched have has had having
""".split())
# A wish or a need: "we recommend she read it", "it is essential that he read this".
_WISHES = frozenset("""recommend recommends recommended require requires required request requests requested demand demands
demanded propose proposes proposed
""".split())
_NEEDS = frozenset("essential important necessary vital crucial imperative critical".split())
_SHORT_IS = re.compile(r"(?:it|that|what|there|he|she|who)'s")
_IS = re.compile(r"is|was|be|been|are|were|seems?|seemed|becomes?|became|" + _SHORT_IS.pattern)
_ASKS_THAT = frozenset({"ask", "asks", "asked"})
# These two report a wish or a fact: "I suggest he read it", "the evidence suggests he read it".
_SUGGESTS = frozenset({"suggest", "suggests", "suggested"})
_INSISTS = frozenset({"insist", "insists", "insisted"})
_PEOPLE = frozenset("""i we you they he she everyone teacher teachers professor doctor doctors nurse therapist lawyer boss
manager coach editor librarian tutor mother father mom dad mum parents wife husband sister brother friend friends
""".split())
# A capital can also start the sentence: "Evidence suggests he read it" has no person in it.
_NO_PERSON = frozenset("""evidence data research testimony history everything nothing something this that it which what
records logs reports results studies notes letters emails documents facts findings sources signs clues tests
footage surveillance intelligence paperwork proof context experience legend rumor rumour gossip common
""".split())
_FACTS = re.compile(r"\w+(?:tion|sion|[lr]ysis|thesis|ics|ness|ology|graphy)")  # "Analysis", "Documentation"
_ALREADY_ASKED = frozenset({"as", "if", "when", "where"})


def _keep_case(pattern: str) -> "re.Pattern[str]":
    return re.compile(pattern, re.IGNORECASE)


_HAVE = frozenset({"have", "has", "had", "having"})
_HAVE_NOT = frozenset({"haven't", "hasn't", "hadn't"})
_SUBJECTS = frozenset({"i", "we", "they", "he", "she"})
_QUESTION_WORDS = frozenset({"what", "which", "who", "whom", "whose", "when", "where", "why", "how"})
_TURNS_AROUND = frozenset({"not", "no", "never", "nor", "neither", "seldom", "rarely", "only", "hardly", "scarcely", "barely", "little"})
_PREPOSITIONS = frozenset("in on at by for from of to with since until till after before during over under this last next".split())
_AUXILIARIES = frozenset("do does did don't doesn't didn't will would can could shall should may might must".split())
_JOINS_CLAUSES = frozenset({"and", "but", "or", "so", "then"})
_BEFORE_HAVE = re.compile(r"i|we|they|he|she|you|who|to|not|.*n't|.*'(?:ll|d)|will|would|can|could|cannot|shall|should|may|might|must")
_ADVERB = re.compile(r"also|then|once|just|only|never|ever|always|often|even|still|(?!family|reply|supply|fly|july)[a-z]+ly")
_DETERMINER = re.compile(_THE + r"|\w+'s")


def _words_before(text: str, end: int) -> List[str]:
    """The last words and marks of *text* before *end*, in lower case."""
    return re.findall(r"[\w'’]+|[.!?;:,]", text[max(end - 60, 0):end].lower().replace("’", "'"))


def _have_asks(before: List[str], subject: str) -> bool:
    """Whether the "have" that ends *before* asks a question about *subject*, so that a participle follows.

    "Have you read it?" and "What books have you read?" ask. In "she had you read it" and "I will have you read it",
    "have" means to make somebody do something, and the verb after it has its plain form.
    """
    if subject in _SUBJECTS or before[-1] in _HAVE_NOT:
        return True
    if before[-1] == "having" or (subject == "you" and before[-1] == "has"):
        return False
    clause = before[:-1]
    for index in range(len(clause) - 1, -1, -1):
        if not clause[index][0].isalnum():
            clause = clause[index + 1:]
            break
    if not clause or (subject == "you" and clause[-1] in _JOINS_CLAUSES):
        return True
    if _BEFORE_HAVE.fullmatch(clause[-1]):
        return False
    asks = [index for index, word in enumerate(clause) if word in _QUESTION_WORDS or (word in _TURNS_AROUND and index == 0)]
    if not asks:
        # Somebody before "have" makes the other one read: "the teacher had you read it". A time does not: "since Monday".
        somebody = _DETERMINER.fullmatch(clause[0]) or (len(clause) > 2 and _DETERMINER.fullmatch(clause[-2])
                                                        and clause[-3] not in _PREPOSITIONS)
        return not somebody and (clause[0] in _PREPOSITIONS or before[-1] != "had")
    # Another verb or a subject after the question word: "what did the teacher have you read", "what my boss had you read".
    between = clause[asks[-1] + 1:]
    return _AUXILIARIES.isdisjoint(between) and not (between and _DETERMINER.fullmatch(between[0]))


def _participle(match: "re.Match[str]") -> str:
    """"red" for the participle in "have you read it?", and "reed" for the plain form in "she had you read it".

    espeak-ng reads the participle after any "have".
    """
    asks = _have_asks(_words_before(match.string, match.end("have")), match.group("subject").lower())
    return match.group(1) + ("red" if asks else "reed")


def _is_name(word: str, text: str) -> bool:
    """Whether *word*, in lower case, is written as the name of a person in *text*: "Mary suggested"."""
    name = word[:1].upper() + word[1:]
    return word not in _NO_PERSON and not _FACTS.fullmatch(word) and re.search(r"(?<!\bthe )(?<!\bThe )\b" + re.escape(name) + r"\b", text) is not None


def _wishes(before: List[str], subject: str, joined: bool, text: str) -> bool:
    """Whether *before*, the words before *subject*, ends with a wish or a need, so that the verb has its plain form.

    *joined* says that "that" or an article stood between the two. "As requested, she read it" and "the request he read"
    are no wish, and "the important witness read it" is no need. "Suggest" and "insist" are a wish when a person says so
    of somebody else: "the evidence suggests he read it" and "he insists he read it" tell what happened. *text* is the
    text as written, where a name has its capital.
    """
    verb, rest = before[-1], before[:-1]
    if verb in _WISHES | _NEEDS or (joined and verb in _ASKS_THAT):
        if joined or not rest:
            return True
        if verb in _NEEDS and subject not in _SUBJECTS:
            while rest and (_ADVERB.fullmatch(rest[-1]) or rest[-1] in {"very", "so", "not"}):
                rest.pop()
            return bool(rest) and _IS.fullmatch(rest[-1]) is not None
        return _SHORT_IS.fullmatch(rest[-1]) is not None or not (
            rest[-1] in _ALREADY_ASKED or _DETERMINER.fullmatch(rest[-1]))
    if verb not in _SUGGESTS | _INSISTS:
        return False
    helped = False
    while rest and (_ADVERB.fullmatch(rest[-1]) or rest[-1] in _PLAIN_AFTER | {"strongly", "to", "not"}):
        helped = rest.pop() in _PLAIN_AFTER or helped
    speaker = rest[-1].partition("'")[0] if rest else ""
    if verb in _INSISTS and speaker == subject:
        return False
    if speaker in _PEOPLE:
        return True
    # One name takes "suggests": "Scans suggest he read it" is no name, "Mary and John suggest" and "did Mary suggest" are.
    many = verb in {"suggest", "insist"} and not helped and rest[-2:-1] != ["and"]
    asked = len(rest) > 1 and rest[-2] in _AUXILIARIES
    return bool(speaker) and (asked or not many) and _is_name(speaker, text)


def _read_in_the_past(match: "re.Match[str]") -> str:
    """"red" for the past tense of read, or the text as it is after an auxiliary verb.

    An adverb and the subject can stand between the two: "did he really read", "did the teacher read". After "have"
    it is the participle, which sounds as the past tense.
    """
    before = _words_before(match.string, match.end(1))
    while before and _ADVERB.fullmatch(before[-1]):
        before.pop()
    if before and before[-1] in _PLAIN_AFTER - _HAVE - _HAVE_NOT:
        return match.group()
    subject = before.pop() if before else ""
    article = bool(before) and subject not in _SUBJECTS and _DETERMINER.fullmatch(before[-1]) is not None
    if article:
        before.pop()
    joined = bool(before) and before[-1] == "that"
    if joined:
        before.pop()
    if before and _wishes(before, subject, joined or article, match.string[max(match.start() - 60, 0):match.start()]):
        return match.group()
    if joined or not before or before[-1] not in _PLAIN_AFTER | _HAVE_NOT:
        return match.group(1) + "red"
    if before[-1] in _HAVE | _HAVE_NOT:
        return match.group(1) + ("red" if _have_asks(before, subject) else "reed")
    return match.group()


def _next(starts: List[int], position: int) -> int:
    """The first of the sorted *starts* at *position* or after it, or -1."""
    index = bisect.bisect_left(starts, position)
    return starts[index] if index < len(starts) else -1


_READ_A_THING = _keep_case(r"((?:^|[.!?;:]\s+|\b(?:and|but|so|then|because|that)\s+)[\"“]?(?:I|we|they)\s+)read"
                           r"(?=\s+(?:a|an|the|your|his|her|their|my|our|this|that|it|about|some|two|three)\b)")
_HABIT_WORD = _keep_case(r"\b" + _HABIT + r"\b")


def _read_once(text: str) -> str:
    """*text* with the past tense in "I read a menu", unless a word later in the clause shows a habit."""
    marks = [mark.start() for mark in re.finditer(r"[.!?;]", text)]
    habits = [habit.start() for habit in _HABIT_WORD.finditer(text)]

    def spell(match: "re.Match[str]") -> str:
        habit, mark = _next(habits, match.end()), _next(marks, match.end())
        return match.group() if habit >= 0 and (mark < 0 or habit < mark) else _read_in_the_past(match)

    return _READ_A_THING.sub(spell, text)


_WHEN_DO = _keep_case(r"\b(?:when|what\s+time|how\s+(?:late|early))\s+(?:do|does|did|will|would|should|can)\s+")
_CLOSE_VERB = _keep_case(r"\bclose(?=\s*(?:$|[?.!])|\s+(?:today|tonight|tomorrow|on|at|for|in|down)\b)")


_OTHER_SUBJECT = r"(?!(?:I|you|he|she|it|we|they|people|what|that|which|who|how|why|where|when)\b)"
"""A word after be that starts another clause: "that is what I always used to say"."""


def _used_to(match: "re.Match[str]") -> str:
    """"used" as the habit after a person or an adverb, and as it is in "it is never used to make bread"."""
    served = match.group(1) and re.fullmatch(r"always|never|also|really|once", match.group(2), re.IGNORECASE)
    return match.group() if served else match.group(1) + match.group(2) + match.group(3) + "yoost"


_TO_BE = re.compile(r"\s+to\s+be\b", re.IGNORECASE)
_PLACE_CLAUSE = re.compile(r"\b(?:where|what|who)\b[^.?!;:,]*$", re.IGNORECASE)
_HABIT = re.compile(r"\s+to\s+(?:have|live|like|love|hate|want|belong)\b", re.IGNORECASE)
_PLACE_ONLY = re.compile(r"\b(?:where|what|who)\s+(?:the|an?|my|your|his|her|its|our|their|this|that)\s+(?:\w+\s+){1,2}$", re.IGNORECASE)
"""A clause of a place and be alone: "where the mall is". In "the room where we met is used to have meetings" be serves."""
_CLAUSE_LENGTH = 80
"""How far before the verb the word that starts its clause is looked for."""


def _used_to_be(match: "re.Match[str]") -> str:
    """"used" as it is in "a fake name is used to be anonymous", and as the habit in "where the mall is now used to be".

    The verb be before it belongs to "used", unless "where", "what" or "who" has started a clause that ends in it. A
    thing can serve "to have meetings", so before another verb than be that clause must hold no verb of its own."""
    start = match.start()
    before = match.string[max(0, start - _CLAUSE_LENGTH):start]
    ends_a_clause = (_TO_BE.match(match.string, match.end()) and _PLACE_CLAUSE.search(before)
                     or _HABIT.match(match.string, match.end()) and _PLACE_ONLY.search(before))
    return match.group() if match.group(1) and not ends_a_clause else match.group(1) + "yoost"


def _close_in_a_question(text: str) -> str:
    """*text* with the verb in "When does the shop close?": the first close that fits after the question word."""
    marks = [mark.start() for mark in re.finditer(r"[.?!;]", text)]
    questions = [(question.start(), question.end()) for question in _WHEN_DO.finditer(text)]
    starts = [start for start, _ in questions]
    pieces, done = [], 0
    for close in _CLOSE_VERB.finditer(text):
        first = bisect.bisect_left(starts, done)
        if first == len(questions) or questions[first][1] > close.start():
            continue
        # The last question word before the verb is the one that shares its clause, if any does.
        asked = questions[bisect.bisect_left(starts, close.start()) - 1]
        mark = _next(marks, asked[1])
        if asked[1] <= close.start() and (mark < 0 or mark >= close.start()):
            pieces += [text[done:close.start()], "cloze"]
            done = close.end()
    return "".join(pieces) + text[done:]


_Rule = Union[Tuple["re.Pattern[str]", Union[str, Callable[["re.Match[str]"], str]]], Callable[[str], str]]


def _orders(words: str) -> List[_Rule]:
    """One rule for each ``word=spelling`` of *words*: the verb at the start of a clause and before an object."""
    pairs = (pair.split("=") for pair in words.split())
    return [(_keep_case(_ORDER + word + r"(?=\s+" + _OBJECT + ")"), r"\1" + spelling) for word, spelling in pairs]


# Each family of rules names its entry of the English Wiktionary, https://en.wiktionary.org/wiki/<entry>, which gives both
# readings of the homograph.
_CONTEXT_RULES: Tuple[_Rule, ...] = (
    # Orders. espeak-ng reads the noun or the adjective in each of these (Wiktionary: close, present, perfect, record,
    # contract, separate, estimate, coordinate, moderate, increase, house, transfer, insult, wind).
    *_orders("close=cloze present=presentt perfect=perfectt record=recorde contract=contractt separate=separaite "
             "estimate=estimaite coordinate=coordinaite moderate=moderaite increase=inkreece house=howze "
             "transfer=transferr insult=insultt wind=weind"),
    # close: "the shops close at nine" (Wiktionary: close).
    (_keep_case(r"\b((?:shops|stores|banks|offices|schools|markets|doors|gates|bars|restaurants|pubs|museums|libraries|"
                r"borders|polls|windows|eyes)\s+)close\b(?!\s+(?:to|by|together|enough)\b)"), r"\1cloze"),
    _close_in_a_question,
    # use: a verb before an object, and at the start of a sentence unless "of" or a verb comes next (Wiktionary: use).
    (_keep_case(r"(?<!\bthe )(?<!\ban )(?<!\ba )(?<!\bno )(?<!\bin )(?<!\bof )(?<!\bany )(?<!\bits )(?<!\bthis )"
                r"(?<!\bfor )(?<!\bmuch )(?<!\bgood )(?<!\bbest )(?<!\bmake )(?<!-)\buse(?=\s+" + _OBJECT + ")"), "uze"),
    (_keep_case(r"((?:^|[.!?]\s+|\b(?:please|only|n['’]t|not|always|never|also|often|people|users|customers)\s+)[\"“]?)use"
                r"(?=\s+(?!of\b|is\b|was\b|has\b|cases?\b|by\b|and\b|or\b|in\b|cars?\b|to\b)\w)"), r"\1uze"),
    # "used to" is [juːst] for a habit and after be, get and become, and [juːzd] for a thing that serves to do something
    # (Wiktionary: used, used to).
    (_keep_case(r"\b((?:get|gets|got|gotten|getting|become|becomes|became|grow|grew|grown)\s+(?:(?:quite|so|very|more|really|pretty)\s+)?)used(?=\s+to\b)"), r"\1yoost"),
    (_keep_case(r"(\b" + _BE + r"\s+(?:(?:not|so|very|quite|more|now|already|still|just|well|yet|also|all|\w+ly)\s+){0,3})used"
                r"(?=\s+to(?:\s*(?:[.,;!?]|$)|\s+(?:it|this|that|these|those|the|an?|my|your|his|her|their|our|him|them|you|me|us|such|"
                r"(?!(?:br|s|r|str|sw|st|cl|spr|wr|fl)ing\b)\w+ing)\b))"), r"\1yoost"),
    # Not for a thing after be: "it is never used to make bread".
    (_keep_case(r"((?:\b" + _BE + r"\s+(?:" + _OTHER_SUBJECT + r"\w+\s+){0,2})?)\b(" + _PRONOUN + "|" + _PERSON + r")(\s+)used(?=\s+to\b)"), _used_to),
    # Not for a thing after be here either: "this room is also used to have meetings".
    (_keep_case(r"((?:\b" + _BE + r"\s+(?:(?:not|also|never|always|really|once|now|often|still|already|sometimes|only|"
                r"just|\w+ly)\s+){0,3})?)\bused(?=\s+to\s+(?:be|have|live|like|love|hate|think|want|know|belong|contain|believe)\b)"),
     _used_to_be),
    (re.compile(r"((?:[a-z,]\s+[A-Z][a-z]+|\b(?:Tom|Mary|John|[A-Z][a-z]*[aeiy]))\s+)used(?=\s+to\s+(?!make\b)[a-z])"), r"\1yoost"),
    (re.compile(r"\b([A-Z][a-z]+\s+)used(?=\s+to\s+(?:work|go|play|say|get|come|do|eat|drink|smoke|teach|swim|sing|study|own|"
                r"visit|ask|hang|ride|give|walk|call|run|tell|buy|write|help|date|dance|cook|drive|sleep|wear|sit|spend|feel|"
                r"see|read|speak|watch|travel|wait|call|take)\b)"), r"\1yoost"),
    (_keep_case(r"\b((?:had|has|have)\s+to\s+)use(?=\s+(?!of\b|by\b|in\b|as\b)\w)"), r"\1uze"),
    # excuse, the verb (Wiktionary: excuse).
    (_keep_case(r"((?:^|[.!?,]\s+|\b(?:please|to|you|we|I|they|not|will|would|can|could|must|should|may|might|n['’]t)\s+|n['’]t\s+)"
                r"[\"“]?)excuse(?=\s+(?:me|us|it|him|her|them|my|your|the|our|his|their|this|that|\w+sel(?:f|ves))\b)"),
     r"\1exkuze"),
    # read, the plain form: "read-only", and "she had him read it". espeak-ng reads the participle after any "have"
    # (Wiktionary: read, for this and the rules down to _read_once).
    (_keep_case(r"(?<![-\w])read(?=-\w)"), "reed"),
    (_keep_case(r"\b((?:have|has|had|having)\s+(?:(?:him|me|us)|(?:her|them)(?=\s+read\s+" + _OBJECT + r"))\s+)read\b(?!-)"),
     r"\1reed"),
    # read, the participle in a question: "has she read it", "have we never read it".
    (_keep_case(r"\b((?P<have>(?:have|has|had)(?:n['’]t)?)\s+(?P<subject>I|you|we|they|he|she)\s+"
                r"(?:(?:never|ever|just|already|really|even|\w+ly)\s+)?)read\b(?!-)"), _participle),
    # "Has the teacher read it?" Not "have", which is an order in "Have your son read this". In "which has its own read"
    # it is a noun.
    (_keep_case(r"\b((?P<have>ha[sd](?:n['’]t)?)\s+(?P<subject>(?:" + _THE + r"\s+\w+|any(?:one|body)|every(?:one|body)))\s+"
                r"(?:(?:never|ever|just|already|really|even|\w+ly)\s+)?)read(?=\s*\?|\s+" + _OBJECT + ")"), _participle),
    # read, the past tense. Only the third person or a word for a past time shows it.
    (_keep_case(r"\b((?:he|she)\s+(?:(?:also|then|once|just|only|never|quickly|slowly|carefully)\s+)?)read\b(?!-)"),
     _read_in_the_past),
    (re.compile(r"\b((?!(?:" + _NO_NAME + r")\b)[A-Z][a-z]*[a-rt-z]\s+)read(?=\s+(?:the|an?|his|her|this|that|it|my|their|all|"
                r"some|about|in)\b)"), _read_in_the_past),
    (_keep_case(r"\b((?:I|you|we|they|it|who|[a-z]+)\s+)read(?=\s[^.!?;]{0,200}\b" + _PAST_TIME + r"\b)"), _read_in_the_past),
    (_keep_case(r"\b((?:I|we|they)\s+just\s+)read\b(?!-)"), _read_in_the_past),
    (_keep_case(r"\b((?:I|we)\s+)read(?=\s+(?:somewhere|that\s+(?:he|she|it|they|the|you|a|there)|in\s+the\s+(?:news)?papers?)\b)"),
     _read_in_the_past),
    # "I read a menu", with nothing that shows a habit in the clause, tells what happened. "I read the news every day",
    # "I read books" and an order after "and" keep the plain form.
    _read_once,
    # increase and decrease after a plural noun are verbs: "prices increase every year". "A sales increase" is a noun
    # (Wiktionary: increase, decrease).
    (_keep_case(r"((?:^|[.!?;:,]\s*|\b(?:the|these|those|our|their|your|my|his|her|its|all|most|many|some|if|as|when|that|"
                r"and|while|because|[a-z]+[^aeious\W]al|food|gas|house|energy|oil|fuel|rent|water)\s+)(?!this\b|his\b|is\b|was\b|has\b|news\b|sales\s+(?:in|de)crease\s+(?:over|during|after|from|by)\b)"
                r"[a-z]+[^s\W]s\s+(?:will\s+|could\s+|may\s+|would\s+|can\s+|might\s+|should\s+|often\s+|always\s+|usually\s+)?)"
                r"(in|de)crease(?=\s*(?:$|[.!?;,])|\s+(?:every|each|by|with|when|as|if|over|during|again|slowly|quickly|slightly|"
                r"sharply|rapidly|steadily|significantly|faster|the|your|our|their|from|because|after|and)\b)"),
     lambda m: m.group(1) + ("inkreece" if m.group(2).lower() == "in" else "decreese")),
    (_keep_case(r"\b((?:to|will|would|can|could|may|might|should|must|not|n['’]t|I|we|they|you)\s+)increase\b"), r"\1inkreece"),
    # import, the noun before another noun: "import taxes", "an import ban" (Wiktionary: import).
    (_keep_case(r"(?<!\bI )(?<!\bwe )(?<!\bthey )(?<!\byou )(?<!\bto )(?<!\bwill )(?<!\bcan )(?<!\bmust )(?<!\bshould )(?<!\bcould )(?<!\bwould )(?<!\bmay )"
                r"(?<!\bmight )(?<!\bshall )(?<!\bcannot )(?<!n['’]t )(?<!\bnot )(?<!\bwho )\bimport(?=\s+(?:tax(?:es)?|dut(?:y|ies)|tariffs?|bans?|quotas?|business(?:es)?|rules?|prices?|costs?|"
                r"restrictions?|licen[cs]es?|permits?|volumes?|controls?|markets?|trade|growth|demand)\b)"), "inport"),
    # A verb in -ate after a plural noun: "experts estimate that", "students graduate in June" (Wiktionary:
    # estimate, graduate).
    (_keep_case(r"\b([a-z]+[^s\W]s\s+)(?<!\bthis )(?<!\bis )(?<!\bwas )estimate(?=\s+(?:that|the|it|there|a)\b)"), r"\1estimaite"),
    (_keep_case(r"((?:^|\b(?:please|people|[a-z]+[^s\W]s)\s+)(?<!\bthis )(?<!\bis )(?<!\bwas )(?<!['’]s ))graduate"
                r"(?=\s+(?:from|in|with|this|next|at|on|early|every)\b)"), r"\1grajooate"),
    # The nouns and adjectives in -ate that espeak-ng reads as a verb (Wiktionary: advocate, duplicate, delegate).
    (_keep_case(_A + r"(?<!to )advocate(?!d?\s+" + _OBJECT + r")\b"), r"\1advoket"),
    (_keep_case(r"\b(" + _ADVOCATE_KINDS + r"\s+)advocate(s?)\b"), r"\1advoket\2"),
    (_keep_case(r"\badvocates(?=\s+(?:say|said|argue|argued|are|were|have|had|claim|believe|who|warn|hope|want)\b)"), "advokets"),
    (_keep_case(r"\b((?:an?|the|this|each|one|every|another)\s+)(du|de)(plic|leg)ate(?!\s+" + _OBJECT + r")\b"),
     lambda m: m.group(1) + (m.group(2) + m.group(3)).replace("deleg", "delleg") + ("ket" if m.group(2).lower() == "du" else "et")),
    (_keep_case(r"\b((?:the|these|those|many|some|all|\d+)\s+)delegates\b"), r"\1dellegets"),
    # produce, the food (Wiktionary: produce).
    (_keep_case(r"\b((?:fresh|organic|local|locally\s+grown|farm|garden|seasonal|agricultural|raw|home-?grown)\s+)produce\b"
                r"(?!\s+" + _OBJECT + ")"), r"\1prohdooce"),
    # refuse, the waste (Wiktionary: refuse).
    (_keep_case(r"\brefuse(?=\s+(?:collect(?:ion|ors?)|bins?|trucks?|dumps?|disposal|sacks?|heaps?|containers?)\b)"), "reffuce"),
    # lead, the metal (Wiktionary: lead).
    (_keep_case(r"\blead(?=(?:\s+(?:pipes?|paints?|poisoning|pencils?|acetate|bullets?|crystal|weights?|solder|oxide|ions?|"
                r"levels|contamination|exposure|content|mines?|ore)|-(?:acid|free|based|lined))\b)"), "led"),
    (_keep_case(r"\b((?:" + _METAL + r"(?:\s+and|\s+or|,(?:\s+and|\s+or)?)|contain(?:s|ed|ing)?|made\s+of|traces\s+of|levels\s+of|"
                r"melted|molten)\s+)lead\b(?!\s+(?:the|to|a)\b)"), r"\1led"),
    (_keep_case(r"\blead(?=(?:,|\s+and|\s+or)\s+(?:" + _METAL + r"|gold)\b)"), "led"),
    # wind and wound, to turn (Wiktionary: wind, wound).
    (_keep_case(r"\b((?:" + _PRONOUN + r"|to|will|would|can|could|might|may|['’]ll|['’]d)\s+)wind(s?)(?=\s+(?:up|down|(?:a)?round|through|its|his|her|their|the)\b)"),
     r"\1weind\2"),
    (_keep_case(r"\b((?:roads?|paths?|rivers?|streams?|trails?|lanes?|streets?|stairs?|staircases?|brooks?)\s+(?:that\s+)?)wind(s?)"
                r"(?=\s+(?:up|down|(?:a)?round|through|along|between|over|into|to|its|past)\b)"), r"\1weind\2"),
    (_keep_case(r"\b((?:he|she|they|we|I|it|who|and)\s+)wound(?=\s+(?:up|down|around|round|through)\b)"), r"\1wownd"),
    (_keep_case(r"\b((?:he|she)\s+)wound(?=\s+(?:the|its|his|her|their|a|it)\b)"), r"\1wownd"),
    (_keep_case(r"(?<!\bthe )(?<!\ba )(?<!\bthis )(?<!\bhis )(?<!\bher )\bwound(?=\s+up\s+(?:in|on|at|with|being|\w+ing|dead)\b)"),
     "wownd"),
    # tear, to rip. The drop in the eye is the default, and so is "tear up", to weep (Wiktionary: tear).
    (_keep_case(r"(?<!\ba )(?<!\bthe )(?<!\bsingle )(?<!\bone )\btear(?=\s+(?:up\s+(?!a\s+(?:little|bit|lot)\b))?"
                r"(?:every(?:body|one|thing)|" + _OBJECT + "))"), "teir"),
    (_keep_case(r"\btear(?=\s+(?:down|off|apart|open|out|it|them)\b|(?:\s+in\s+(?:the|an?|my|your|his|her)\s+"
                r"(?:fabric|cloth|muscle|ligament|tendon|meniscus|paper|sail|skin|curtain|shirt|dress|trousers|pants|jeans)\b))"),
     "teir"),
    (_keep_case(r"\b((?:wear\s+and|wear\s*&|muscle|ligament|tendon|meniscus|retinal|ACL)\s+)tear\b"), r"\1teir"),
    (_keep_case(r"\b((?:he|she|it|who)\s+)tears(?=\s+(?:" + _OBJECT + r"|up|down|off|apart|open|out)\b)"), r"\1teirs"),
    # bow, to bend: "take a bow". The weapon and the ribbon are the default (Wiktionary: bow).
    (_keep_case(r"\b(t(?:ake|akes|ook|aking)\s+(?:an?|his|her|their|your|my|one\s+last)\s+(?:final\s+|last\s+)?)bow\b(?!\s+(?:and|tie)\b)"),
     r"\1bhow"),
    (_keep_case(r"\b((?:polite|deep|slight|respectful|courteous|stiff|formal|low)\s+)bow\b(?!\s+(?:and|tie)\b)"), r"\1bhow"),
    (_keep_case(r"\bbow(s?)(?=\s+(?:(?:his|her|their|your|my|our)\s+heads?|down)\b)"), r"bhow\1"),
    (_keep_case(r"\bbow(?=\s+of\s+(?:the|a|his|her|our)\s+(?:ship|boat|vessel|canoe|yacht|submarine)\b|\s+(?:and|to)\s+stern\b)"), "bhow"),
    # dove, the American past of dive (Wiktionary: dove).
    (_keep_case(r"(?<!\ba )(?<!\bthe )(?<!\bwhite )(?<!\bthis )\bdove(?=\s+(?:into|headfirst|head\s+first|under|down|off|for\s+cover|"
                r"right\s+in|straight|deep|in\s+(?:to|after|and)|from\s+the)\b)"), "dohve"),
    # minute, very small (Wiktionary: minute).
    (_keep_case(r"(?<!-)(?<!last )(?<!\d )(?<!five )(?<!ten )\bminute(?=\s+(?:details?|amounts?|quantit(?:y|ies)|particles?|differences?|traces?|fractions?|changes?|"
                r"variations?|scale)\b)"), "my-newt"),
    # content, pleased (Wiktionary: content).
    (_keep_case(r"\b((?:am|are|is|was|were|be|been|feel|feels|felt|seem|seems|seemed|perfectly|quite|very|not|fairly|more)\s+)"
                r"content(?=\s+(?:with|to|just|enough)\b)"), r"\1contente"),
    (_keep_case(r"(['’](?:m|re)\s+)content\b(?!\s+(?:creat|market))"), r"\1contente"),
    (_keep_case(r"((?:^|[.!?,]\s*))content(?=\s+with\b)"), r"\1contente"),
    # object, to protest (Wiktionary: object).
    (_keep_case(r"((?:^|[.!?]\s+|\b(?:please|not|never|always|n['’]t)\s+|n['’]t\s+)[\"“]?)object(?=\s+to\b)"), r"\1abjekt"),
    # Polish at the start of a sentence is the verb before an object. The nail polish is no nationality either
    # (Wiktionary: Polish, polish).
    (re.compile(r"\bPolish(?=\s+(?:the|your|my|it|up|his|her|their|its|them)\b)"), "polish"),
    (re.compile(r"\b((?:[Nn]ail|[Ss]hoe|[Ff]loor|[Ff]urniture|[Ss]ilver|[Cc]ar)\s+)Polish\b"), r"\1polish"),
    # resume, the document (Wiktionary: resume).
    (_keep_case(r"\b((?:my|your|his|her|an?|their|our|\w+['’]s)\s+(?:(?:new|updated|current|old|impressive|good)\s+)?)resume"
                r"(?=\s*(?:$|[.,;:!?)])|\s+(?:and|or|for|is|was|with|that|to|on|in|at|by)\b)"), r"\1résumé"),
    # bass, the fish (Wiktionary: bass).
    (_keep_case(r"\b((?:sea|striped|largemouth|smallmouth|black|grilled|fried)\s+)bass\b"), r"\1bhass"),
    (_keep_case(r"\b((?:catch(?:es|ing)?|caught)\s+(?:(?:a|an|the|some|two|three|very|big|huge|giant|large|small|\w+-pound)\s+)*)bass\b"
                r"(?!\s+(?:player|guitar|line|drum|note|clef|sound|solo))"), r"\1bhass"),
    (_keep_case(r"\bbass(?=\s+(?:fish(?:ing|erman|ermen)|boats?|lures?)\b)"), "bhass"),
    # upbringing has no stress at all after "the" and "my", and the wrong one alone (Wiktionary: upbringing).
    (_keep_case(r"\bupbringing\b"), "uppbringing"),
    # Nice, the city (Wiktionary: Nice, nice).
    (re.compile(r"\b((?:in|to|from|near|of|at|around|via|through|visit(?:ed)?|and)\s+)Nice\b(?!\s+[A-Z])"), r"\1Neece"),
    (re.compile(r"\bNice(?=,\s+France\b)"), "Neece"),
)
"""Each rule is a pattern and its replacement, or a function of the text. They run in this order."""

_INNER_CAPITAL = re.compile(r"\b(Ma?c)([A-Z][a-z]+)\b")


def _one_word(match: "re.Match[str]") -> str:
    """A name of the table in Mc or Mac without its inner capital: espeak-ng reads "McMahon" as two words."""
    joined = match.group(1) + match.group(2).lower()
    return joined if joined.lower() in _readings("en-us") else match.group()


def respell_english(text: str) -> str:
    """*text* with each homograph that espeak-ng misreads in a spelling that it reads right."""
    text = respell_noises(text)
    text = _INNER_CAPITAL.sub(_one_word, text)
    for rule in _CONTEXT_RULES:
        text = rule(text) if callable(rule) else rule[0].sub(rule[1], text)
    return text


# A word of the text with its possessive, or a number. A clause ends at a line break, or at a mark before a space.
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
_CLAUSE_END = re.compile(r"[,;:.!?]+(?=\W*(?:\s|$))|\n")
_READING = re.compile(r"[^\s,;:.!?]+")
_READING_END = re.compile(r"[,;:.!?\n]+")


@functools.lru_cache(maxsize=None)
def _readings(lang: str) -> Dict[str, Tuple["re.Pattern[str]", str]]:
    """For each word of the table, the pattern of the reading that espeak-ng gives and the right reading."""
    column = {"en-us": 1, "en-gb-x-rp": 3}.get(lang)
    if column is None:
        return {}
    text = resources.files(__package__).joinpath("en_words.tsv").read_text(encoding="utf-8")
    rows = (line.split("\t") for line in text.splitlines() if line and not line.startswith("#"))
    # A linking r or the ending of a possessive can follow the word. Before it, en-gb-x-rp has [ə] for a final [ɐ].
    return {row[0]: (re.compile("(" + re.sub("ɐ$", "[ɐə]", row[column]) + ")((?:[szɹ]|[ᵻɪ]z)?)"), row[column + 1])
            for row in rows if row[column]}


def _clauses(text: str, item: "re.Pattern[str]", end: "re.Pattern[str]") -> List[List["re.Match[str]"]]:
    """The matches of *item* in each clause of *text*, with no empty clause."""
    clauses: List[List["re.Match[str]"]] = [[]]
    ends = [match.start() for match in end.finditer(text)]
    passed = 0
    for match in item.finditer(text):
        while passed < len(ends) and ends[passed] < match.start():
            passed += 1
            if clauses[-1]:
                clauses.append([])
        clauses[-1].append(match)
    return clauses if clauses[-1] else clauses[:-1]


# The sound that a letter has at the start of a word. The other letters, and the pairs with h, tell too little.
_FIRST_SOUND = {"b": "b", "d": "d", "f": "f", "l": "l", "m": "m", "n": "n", "p": "p", "r": "ɹ", "t": "tθð", "v": "v", "z": "z",
                "j": "d", "h": "hɐæəɪ", "s": "sʃ", "g": "ɡdn", "c": "ksʃt", "q": "k", "k": "kn", "w": "whɹ", "y": "jɪ"}
_STRESS = str.maketrans("", "", "ˈˌː")
_PATHS = 12


@functools.lru_cache(maxsize=4096)
def _unlikeness(spelled: str, sound: str) -> float:
    """How little a *sound* fits the letters of *spelled*: by the length and by the first letter."""
    sound = sound.translate(_STRESS)
    first = _FIRST_SOUND.get(spelled[0])
    return abs(len(spelled) - len(sound)) / max(len(spelled), len(sound), 1) + (
        0.2 if first is None else 0.0 if sound[:1] in first else 1.0)


def _align(text: str, words: List["re.Match[str]"], sounds: List["re.Match[str]"]) -> List[int]:
    """The index in *sounds* of each of *words*, all of one clause.

    espeak-ng writes together short words ("in the") and the parts of a compound with a hyphen, and it reads a number,
    and capitals, as several words. The cheapest way through both lists wins, and only the best paths go on, so
    the time grows with the length of the clause.
    """
    plain = [word.group().lower() for word in words]
    several = [2 * len(re.findall(r"\d", word.group())) or (len(word.group()) if word.group().isupper() else 1) for word in words]
    if len(words) == len(sounds) and max(several, default=1) == 1:
        return list(range(len(words)))
    read = [sound.group() for sound in sounds]
    # For each number of words taken: the number of sounds taken, with the cost, and the words and sounds of the last step.
    paths: List[Dict[int, Tuple[float, int, int]]] = [{0: (0.0, 0, 0)}] + [{} for _ in words]

    def step(at: int, sound: int, cost: float, taken: int, heard: int) -> None:
        known = paths[at + taken].get(sound + heard)
        if known is None or cost < known[0]:
            paths[at + taken][sound + heard] = (cost, taken, heard)

    for at, word in enumerate(plain):
        ahead = len(sounds) - (len(words) - at)
        best = sorted(paths[at].items(), key=lambda item: (item[1][0], abs(ahead - item[0])))[:_PATHS]
        paths[at] = dict(best)
        joins = at + 1 < len(plain) and (max(len(word), len(plain[at + 1])) < 6 or text[words[at].end()] in "-\u2011")
        for sound, (cost, _, _) in best:
            step(at, sound, cost + 2, 1, 0)
            if sound == len(sounds):
                continue
            step(at, sound, cost + _unlikeness(word, read[sound]), 1, 1)
            if joins:
                step(at, sound, cost + _unlikeness(word + plain[at + 1], read[sound]) + 0.2, 2, 1)
            for heard in range(1, min(several[at], len(sounds) - sound) + 1 if several[at] > 1 else 1):
                step(at, sound, cost + 0.3, 1, heard)
    places, at = [0] * len(words), len(words)
    sound = min(paths[at], key=lambda taken: paths[at][taken][0] + 2 * (len(sounds) - taken), default=0)
    while at:
        _, taken, heard = paths[at][sound]
        at, sound = at - taken, sound - heard
        places[at:at + taken] = [sound if heard else -1] * taken
    return places


def correct_english(text: str, phonemes: str, lang: str) -> str:
    """*phonemes*, which espeak-ng gave for *text*, with the right reading of the words of the table.

    Another word can sound like the wrong reading, as "bee" sounds like espeak-ng's "bae". So each word is looked up
    at its own place, clause by clause.
    """
    # The respelling "inport" gives import, the noun, its stress.
    phonemes = phonemes.replace("ˈɪnpɔː", "ˈɪmpɔː")
    readings = _readings(lang.lower())
    if not readings:
        return phonemes
    spoken, written = _clauses(phonemes, _READING, _READING_END), _clauses(text, _WORD, _CLAUSE_END)
    if len(spoken) != len(written):
        spoken, written = [list(itertools.chain.from_iterable(spoken))], [list(itertools.chain.from_iterable(written))]
    pieces, done = [], 0
    for sounds, words in zip(spoken, written):
        listed = {}
        for position, match in enumerate(words):
            word = match.group().lower().replace("’", "'")
            entry = readings.get(word) or readings.get(word.rpartition("'")[0])
            if entry:
                listed[position] = entry
        places = _align(text, words, sounds) if listed else []
        for position, (pattern, right) in listed.items():
            sound = sounds[places[position]] if places[position] >= 0 else None
            found = pattern.fullmatch(sound.group()) if sound else None
            if found and sound.start() >= done:
                if right.endswith("ɐ") and found.group(1).endswith("ə"):
                    right = right[:-1] + "ə"
                pieces += [phonemes[done:sound.start()], right, found.group(2)]
                done = sound.end()
    return "".join(pieces) + phonemes[done:]
