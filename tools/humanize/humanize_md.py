#!/usr/bin/env python3
"""
Remove mechanical AI-writing tells from Markdown files without changing what they say.

Rules follow humanize-main/SKILL.md (Wikipedia "Signs of AI writing"):
  §8  dashes as universal connector  -> comma / period / colon / parentheses
  §12 overused AI words              -> plain equivalents (only safe 1:1 swaps)
  §16 sales adjectives               -> dropped
  §19 bold labels on every bullet    -> plain label
  §20 emoji / arrows in headings & bullets, Title Case headings, rule between every section
  §21 curly quotes                   -> straight quotes
  §22 chatbot residue / §4 staged openers -> removed
Code blocks, inline code, YAML front matter, URLs, HTML tags and LaTeX are never touched.
Hard-wrapped paragraphs are unwrapped (one paragraph per line) so that sentence
rules can see whole sentences; rendered output is identical.

Usage: humanize_md.py SRC_ROOT DST_ROOT [--report report.json]
"""
import json
import os
import re
import sys
from collections import Counter

# --------------------------------------------------------------------------- #
# configuration
# --------------------------------------------------------------------------- #

# Projects whose documents *describe* AI tells (before/after examples, phrase
# tables).  Editing their examples would destroy their meaning, so they only
# get the typographic rules, and only outside quotes/tables.
RULEBOOK_PROJECTS = ("humanize-main", "hardikpandya-main")

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u2705\u274C\u2728\u203C\u2049"
    "\u2122\u2139\u2194-\u2199\u21A9\u21AA\u231A\u231B\u2328\u23CF\u23E9-\u23F3"
    "\u23F8-\u23FA\u24C2\u25AA\u25AB\u25B6\u25C0\u25FB-\u25FE\u2B05-\u2B07\u2B1B\u2B1C"
    "\u3030\u303D\u3297\u3299\U0001F1E6-\U0001F1FF]\uFE0F?[\U0001F3FB-\U0001F3FF]?"
)
ZWJ_SEQ_RE = re.compile("(?:" + EMOJI_RE.pattern + "\u200D)+" + EMOJI_RE.pattern)

# words that a careful writer rarely reaches for; only one-to-one swaps that
# keep the meaning are automated (skill §12/§16).  Case of the first letter is kept.
WORD_SWAPS = [
    (r"utiliz(e|es|ed|ing)", {"e": "use", "es": "uses", "ed": "used", "ing": "using"}),
    (r"leverag(e|es|ed|ing)", {"e": "use", "es": "uses", "ed": "used", "ing": "using"}),
    (r"delv(e|es|ed|ing) into", {"e": "look at", "es": "looks at", "ed": "looked at", "ing": "looking at"}),
    (r"showcas(e|es|ed|ing)", {"e": "show", "es": "shows", "ed": "showed", "ing": "showing"}),
    (r"streamlin(e|es|ed|ing)", {"e": "simplify", "es": "simplifies", "ed": "simplified", "ing": "simplifying"}),
    (r"foster(s|ed|ing)?", {None: "encourage", "s": "encourages", "ed": "encouraged", "ing": "encouraging"}),
    (r"bolster(s|ed|ing)?", {None: "support", "s": "supports", "ed": "supported", "ing": "supporting"}),
    (r"supercharg(e|es|ed|ing)", {"e": "speed up", "es": "speeds up", "ed": "sped up", "ing": "speeding up"}),
    (r"revolutioniz(e|es|ed|ing)", {"e": "change", "es": "changes", "ed": "changed", "ing": "changing"}),
]
# phrase -> replacement (whole words, case of first letter preserved)
PHRASE_SWAPS = [
    (r"in order to", "to"),
    (r"a myriad of", "many"),
    (r"myriad of", "many"),
    (r"a plethora of", "many"),
    (r"plethora of", "many"),
    (r"a wide array of", "many"),
    (r"a diverse array of", "many"),
    (r"deep[- ]dive", "close look"),
    (r"game[- ]changer", "big improvement"),
    (r"game[- ]changing", "significant"),
    (r"paradigm shift", "major change"),
    (r"cutting[- ]edge", "latest"),
    (r"ever[- ]evolving", "changing"),
    (r"crucial", "important"),
    (r"pivotal", "important"),
    (r"meticulously", "carefully"),
    (r"meticulous", "careful"),
    (r"intricate", "complex"),
    (r"intricacies", "details"),
    (r"testament to", "sign of"),
    (r"blazing(ly)?[- ]fast", "fast"),
    (r"lightning[- ]fast", "fast"),
    (r"battle[- ]tested", "tested"),
    (r"out[- ]of[- ]the[- ]box", "by default"),
    (r"empowers (\w+) to", r"lets \1"),
    (r"empower (\w+) to", r"let \1"),
    (r"empower(s|ed|ing)?", "enable"),
    (r"unlock(s|ing)? (the |new |your |its |their )?(full )?(power|potential|capabilit\w+|possibilit\w+|value|insight\w*)",
     r"enable \2\3\4"),
    (r"navigat(e|es|ing) (the |through the )?(complexit\w+|challeng\w+|landscape|nuance\w*)", r"handle \2\3"),
    (r"(the|this|that|its|their|a|an|our|your) (\w+ )?landscape", r"\1 \2field"),
    (r"highlights (the importance|how|that|why)", r"shows \1"),
    (r"underscor(es|ed|ing) (the|that|how|why|its)", r"show\1 \2"),
    (r"robust (?!to\b|against\b|statistic)", "reliable "),
    (r"seamless(ly)?", ""),
    (r"effortless(ly)?", ""),
    (r"groundbreaking", ""),
    (r"world[- ]class", ""),
    (r"best[- ]in[- ]class", ""),
    (r"next[- ]generation", ""),
    (r"enterprise[- ]grade", ""),
    (r"simply ", ""),
    (r"stunning(ly)?", ""),
    (r"beautifully", ""),
    (r"vibrant", ""),
    (r"(Additionally|Furthermore|Moreover),", "Also,"),
]
# sentence-leading phrases that only announce; deleted and the sentence re-capitalised
LEAD_DELETE = [
    r"(It's|It is) worth noting that ",
    r"(It's|It is) important to note that ",
    r"(It's|It is) worth mentioning that ",
    r"Needless to say, ",
    r"At the end of the day, ",
    r"In today's (fast-paced |rapidly (evolving|changing) |digital |modern )?(world|landscape|environment|era), ",
    r"Without further ado, ",
    r"Here's what you need to know[:.]?\s*",
    r"Here's the thing[:.]\s*",
]
# adjectives that only sell (skill §16); dropped before a noun
SALES_ADJ = r"(powerful|beautiful|stunning|breathtaking|game-changing|revolutionary|amazing|incredible|awesome)"

# whole sentences that are chat wrappers or staged openers (skill §4, §22)
SENTENCE_KILL = [
    r"I hope this helps[^.!?]*[.!?]",
    r"Hope this helps[^.!?]*[.!?]",
    r"Great question[^.!?]*[.!?]",
    r"Certainly!",
    r"Of course!",
    r"Happy coding[^.!?]*[.!?]",
    r"Happy (hacking|building|writing|testing)[^.!?]*[.!?]",
    r"Let's dive (right )?in[^.!?]*[.!?]",
    r"Let's dive into [^.!?]*[.!?]",
    r"Let's get started[^.!?]*[.!?]",
    r"Let's explore [^.!?]*[.!?]",
    r"Let's break (this|it) down[^.!?]*[.!?]",
    r"Let that sink in[.!]",
    r"Read that again[.!]",
    r"Let me know if you (have|need|want)[^.!?]*[.!?]",
    r"Feel free to (reach out|open an issue|ask|contact)[^.!?]*[.!?]",
    r"Let's build the future[^.!?\n]*",
]

STRAIGHT_QUOTES = {
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"',
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
    "\u2026": "...",
}

# words a title-case heading keeps lower anyway
SMALL_WORDS = {"a", "an", "the", "and", "or", "but", "nor", "for", "so", "yet", "of", "to",
               "in", "on", "at", "by", "up", "as", "vs", "via", "with", "from", "into",
               "over", "per", "if", "is", "are", "be", "not", "than", "then", "when", "how",
               "what", "why", "your", "you", "it", "its", "this", "that", "we", "our", "i",
               "it's", "you're", "we're", "don't", "isn't", "what's", "here's", "there's",
               "does", "do", "should", "can", "will", "about", "before", "after", "without"}

CONJ_LEADS = re.compile(
    r"^(which|who|whom|whose|where|but|and|or|nor|so|yet|not|no|never|even|especially|"
    r"including|like|such as|as|because|since|though|although|unless|if|when|whenever|while|"
    r"whether|rather|instead|meaning|namely|except|plus|minus|e\.g\.|i\.e\.)\b",
    re.I,
)
COMMA_LEADS = re.compile(
    r"^(from|to|for|with|without|in|on|at|by|of|via|just|only|then|either|particularly|notably|"
    r"specifically|primarily|chiefly|largely|perhaps|presumably|arguably|essentially|basically|"
    r"generally|preferably|possibly|probably|likely|unlike|among|between|beyond|despite|during|"
    r"until|toward|towards|under|across|against|along|within|throughout|regardless|apart|aside|"
    r"together|as well as|much|far|well|hence|a\.k\.a\.|aka|sometimes|always|never|"
    r"ideally|usually|typically|often|mostly|roughly|about|around|up to|at least|at most|"
    r"more|less|mainly|partly|whichever|whatever|however|otherwise|hence|thus|say|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|\d)\b",
    re.I,
)
_VERBS = (
    r"is|are|was|were|has|have|had|does|do|did|can|cannot|can't|could|will|won't|would|should|"
    r"shouldn't|may|might|must|gets?|means?|makes?|keeps?|lets?|takes?|gives?|goes|comes?|works?|"
    r"looks?|shows?|tells?|becomes?|stays?|returns?|runs?|needs?|uses?|reads?|writes?|checks?|adds?|"
    r"removes?|handles?|happens?|applies|apply|exists?|matters?|fails?|passes|pass|prints?|sends?|"
    r"calls?|creates?|starts?|stops?|ends?|opens?|closes?|loads?|saves?|stores?|holds?|contains?|"
    r"covers?|counts?|depends?|requires?|expects?|assumes?|remains?|turns?|wins?|loses?|"
    r"never|always|only|also|just|simply|still|already|usually|often|rarely|then|now"
)
CLAUSE_LEAD = re.compile(
    r"^(?:(?:it|this|that|they|you|we|there|these|those|each|every|everything|nothing|something|"
    r"someone|anyone|nobody|he|she|i|"
    r"(?:the|a|an|your|our|its|their|his|her|my|no|each|every|any|some|most|all|both|"
    r"neither|either|another|the same|the other)\s+\w+(?:\s+\w+)?)"
    r"(?:'s|'re|'ll|'ve|'d|\s+(?:" + _VERBS + r"))"
    r"|[A-Za-z][\w'-]*\s+(?:" + _VERBS + r"))\b",
    re.I,
)

CORPUS_LOWER = set()
CORPUS_TEXT = ""
UNWRAP_ONLY = os.environ.get("UNWRAP_ONLY") == "1"
# optional English word list (lowercase) used to decide whether a heading word is an ordinary word
KNOWN_WORDS = set()
try:  # pip install english-words
    from english_words import get_english_words_set
    KNOWN_WORDS = get_english_words_set(["web2"], lower=True)
except Exception:
    _wl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "english_words.json.gz")
    if os.path.exists(_wl):
        import gzip
        import json
        with gzip.open(_wl, "rt", encoding="utf-8") as _fh:
            KNOWN_WORDS = set(json.load(_fh))


def build_corpus(root):
    """Lower-case vocabulary of all prose in the tree (used for heading case)."""
    global CORPUS_LOWER, CORPUS_TEXT
    chunks = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if f.lower().endswith(".md"):
                with open(os.path.join(dp, f), encoding="utf-8", errors="replace") as fh:
                    txt = fh.read()
                txt = re.sub(r"```.*?```", "", txt, flags=re.S)
                txt = re.sub(r"`[^`]*`", "", txt)
                chunks.append("\n".join(l for l in txt.split("\n") if not l.startswith("#")))
    CORPUS_TEXT = "\n".join(chunks)
    CORPUS_LOWER = set(re.findall(r"(?<![A-Za-z])[a-z][a-z']+\b", CORPUS_TEXT))


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def keep_case(src, repl):
    """Copy the capitalisation of the first letter of *src* onto *repl*."""
    if not repl:
        return repl
    if src[:1].isupper():
        return repl[0].upper() + repl[1:]
    return repl


def cap_first(s):
    m = re.search(r"[A-Za-z]", s)
    if not m:
        return s
    i = m.start()
    return s[:i] + s[i].upper() + s[i + 1:]


class Protector:
    """Swap inline code / URLs / HTML / LaTeX for placeholders and back."""

    PATTERNS = [
        re.compile(r"`+[^`\n]*?`+"),                       # inline code
        re.compile(r"\$\$[^$]+\$\$|\$[^$\n]+\$"),           # LaTeX
        re.compile(r"!\[[^\]]*\]\([^)]*\)"),                # images (whole)
        re.compile(r"\]\([^)]*\)"),                         # link targets
        re.compile(r"<[^>\n]+>"),                           # html tags / autolinks
        re.compile(r"https?://\S+"),                        # bare urls
        re.compile(r"\[\^[^\]]+\]"),                        # footnote refs
        re.compile(r"\{\{[^}]*\}\}|\{%[^%]*%\}"),           # template tags
        re.compile(r"\$[A-Z_][A-Z0-9_]*\b"),                # $ENV_VARS
        re.compile(r"\b\w+(?:_\w+)+\b"),                    # snake_case identifiers
        re.compile(r"\b(?:[\w.-]+/)+[\w.-]+\b|\b[\w-]+\.(?:md|py|ts|tsx|js|json|yml|yaml|sh|toml|txt|html|css|cff|lock)\b"),  # paths
    ]

    def __init__(self):
        self.store = []

    def protect(self, text):
        def sub(m):
            self.store.append(m.group(0))
            return "\x00%d\x00" % (len(self.store) - 1)
        for pat in self.PATTERNS:
            text = pat.sub(sub, text)
        return text

    def restore(self, text):
        def back(m):
            return self.store[int(m.group(1))]
        for _ in range(10):
            if "\x00" not in text:
                break
            text = re.sub(r"\x00(\d+)\x00", back, text)
        return text


# --------------------------------------------------------------------------- #
# block structure
# --------------------------------------------------------------------------- #

RE_HEADING = re.compile(r"^\s{0,3}#{1,6}(\s|$)")
RE_LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
RE_TABLE = re.compile(r"^\s*\|")
RE_HR = re.compile(r"^\s{0,3}(-{3,}|\*{3,}|_{3,})\s*$")
RE_SETEXT = re.compile(r"^\s{0,3}(=+|-+)\s*$")
RE_QUOTE = re.compile(r"^\s*>")
RE_HTML = re.compile(r"^\s*<(?:/?[a-zA-Z][\w-]*|!--)")
RE_LINKDEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s")
RE_FENCE = re.compile(r"^\s*(```|~~~)")
RE_HARD_BREAK = re.compile(r"(  |\\)$")


def classify(line):
    if RE_FENCE.match(line):
        return "fence"
    if not line.strip():
        return "blank"
    if RE_HEADING.match(line):
        return "heading"
    if RE_HR.match(line):
        return "hr"
    if RE_TABLE.match(line):
        return "table"
    if RE_QUOTE.match(line):
        return "quote"
    if RE_LIST.match(line):
        return "list"
    if RE_HTML.match(line):
        return "html"
    if RE_LINKDEF.match(line):
        return "linkdef"
    return "para"


def unwrap(lines):
    """Join hard-wrapped lines of paragraphs, list items and quotes into one line each."""
    out = []      # list of [kind, text]
    in_fence = None
    for line in lines:
        if in_fence:
            out.append(["code", line])
            if RE_FENCE.match(line) and line.strip().startswith(in_fence):
                in_fence = None
            continue
        kind = classify(line)
        if kind == "fence":
            in_fence = RE_FENCE.match(line).group(1)
            out.append(["code", line])
            continue
        prev = out[-1] if out else None
        # setext underline directly under a paragraph: keep as-is, never treat as rule
        if kind == "hr" and prev and prev[0] == "para":
            out.append(["setext", line])
            continue
        if kind == "hr" and RE_SETEXT.match(line) and prev and prev[0] == "para":
            out.append(["setext", line])
            continue
        label_line = re.match(r"^\s*\*\*[^*\n]{1,60}?:?\*\*:?(?:\s|$)", line)
        if label_line and prev and prev[0] in ("para",) and not RE_HARD_BREAK.search(prev[1]) \
                and re.match(r"^\s*\*\*[^*\n]{1,60}?:?\*\*:?(?:\s|$)", prev[1]):
            prev[1] = prev[1].rstrip() + "  "  # keep "**Label:** value" lines apart (hard break)
        if prev and not RE_HARD_BREAK.search(prev[1]):
            if kind == "para" and prev[0] in ("para", "list") and not re.match(r"^\s{4,}", line) or \
               kind == "para" and prev[0] == "list" and re.match(r"^\s{2,}\S", line):
                prev[1] = prev[1].rstrip() + " " + line.strip()
                continue
            if kind == "para" and prev[0] == "quote" and not line.startswith(" " * 4):
                prev[1] = prev[1].rstrip() + " " + line.strip()
                continue
            if kind == "quote" and prev[0] == "quote":
                pc = re.sub(r"^\s*>\s?", "", prev[1])
                lc = re.sub(r"^\s*>\s?", "", line)
                if pc.strip() and lc.strip() and classify(lc) == "para" and classify(pc) not in ("heading", "table", "fence", "hr") \
                        and not RE_FENCE.match(pc) and not RE_LIST.match(lc):
                    prev[1] = prev[1].rstrip() + " " + lc.strip()
                    continue
        out.append([kind, line])
    return out


# --------------------------------------------------------------------------- #
# the rules
# --------------------------------------------------------------------------- #


class Humanizer:
    def __init__(self, relpath):
        self.rel = relpath.replace(os.sep, "/")
        self.project = self.rel.split("/", 1)[0]
        self.is_rulebook = self.project in RULEBOOK_PROJECTS
        self.is_changelog = "CHANGELOG" in os.path.basename(self.rel).upper()
        self.in_references = False
        self.is_fixture = any(seg in self.rel for seg in ("/tests/fixtures/", "/templates/", "/examples/sample-vault/"))
        self.stats = Counter()
        self.body_prose = ""

    # ---- typography ----------------------------------------------------- #
    def straight_quotes(self, s):
        out = s
        for k, v in STRAIGHT_QUOTES.items():
            if k in out:
                self.stats["curly quotes"] += out.count(k)
                out = out.replace(k, v)
        return out

    # ---- dashes ---------------------------------------------------------- #
    DASH = re.compile(r"\s*(?:\u2014|\u2013|(?<=\s)--(?=\s))\s*")

    def fix_dashes(self, text, kind):
        trail = re.search(r"\s*$", text).group(0)  # keep a trailing hard break ("  ")
        body = text[:len(text) - len(trail)] if trail else text
        return self._fix_dashes(body, kind) + trail

    def _fix_dashes(self, text, kind):
        text2 = re.sub(r"(?<=\w)\u2013(?=\w)", "-", text)   # 12–60 -> 12-60, U+200B–U+FEFF
        if text2 != text:
            self.stats["en dash range"] += 1
            text = text2
        if not re.search(r"\u2014|\u2013| -- ", text):
            return text
        if kind == "quote" and re.match(r"^\s*>?\s*(?:\u2014|--)\s*[A-Z]", text):
            return text  # "— Author" attribution
        # "**Mode A — File path:**"  ->  "**Mode A (File path):**"
        text = re.sub(r"\*\*([^*\u2014\u2013]+?)\s*(?:\u2014|\u2013|--)\s*([^*:]+?):\*\*", r"**\1 (\2):**", text)
        if kind == "heading":
            m = re.search(r"\s*(?:\u2014|\u2013|--)\s*", text)
            before = text[:m.start()]
            if before.count("(") > before.count(")"):
                new = text[:m.start()] + ", " + text[m.end():]
            elif ": " in before and "(" in text[m.end():]:
                new = text[:m.start()] + ", " + text[m.end():]
            elif ": " in before:
                new = re.sub(r"\s*(?:\u2014|\u2013|--)\s*([^\u2014\u2013]+?)\s*$", r" (\1)", text, count=1)
            else:
                new = text[:m.start()] + ": " + text[m.end():]
            new = re.sub(r"\s*(?:\u2014|\u2013|--)\s*", ", ", new)
            self.stats["dash (heading)"] += 1
            return new
        if kind == "table":
            cells = text.split("|")
            for i, c in enumerate(cells):
                if re.search(r"\u2014|\u2013| -- ", c):
                    cells[i] = self._dash_sentence(c, in_table=True)
            return "|".join(cells)
        return self._dash_sentence(text)

    def _dash_sentence(self, text, in_table=False):
        lead_ws = re.match(r"^\s*", text).group(0)
        body = text[len(lead_ws):]
        parts = self.DASH.split(body)
        if len(parts) == 1:
            return text
        out = parts[0]
        i = 1
        while i < len(parts):
            tail = parts[i]
            nxt = parts[i + 1] if i + 1 < len(parts) else None
            inner = tail.strip()
            # paired dashes = parenthetical
            after = nxt.lstrip() if nxt is not None else ""
            after_ok = bool(after) and bool(CONJ_LEADS.match(after) or CLAUSE_LEAD.match(after)
                                            or re.match(r"(is|are|was|were|has|have|had|can|cannot|will|would|should|does|do|did|must|may|might|to|and|or|but|so|then|which|that|who)\b", after))
            limit = 25 if after_ok else 12
            if nxt is not None and 0 < len(inner.split()) <= limit and not re.search(r"[.!?]$", inner) \
                    and not (out.rstrip().endswith((".", "!", "?", ":")) and not after_ok):
                if "," in inner and "(" not in inner:
                    out = out.rstrip() + " (" + inner + ")" + (" " + after if after and after[0] not in ".,;:!?)" else after)
                    self.stats["dash pair -> parens"] += 1
                else:
                    joiner = ", " if not out.rstrip().endswith((",", ":", ";", "(")) else " "
                    if after and after[0] in ".,;:!?)":
                        out = out.rstrip() + joiner + inner + after
                    else:
                        out = out.rstrip() + joiner + inner + ", " + after
                    self.stats["dash pair -> commas"] += 1
                i += 2
                continue
            out = self._join_single(out, tail, in_table)
            i += 1
        out = re.sub(r"[ \t]{2,}", " ", out)
        out = re.sub(r"\s+([,.;:])(?=[\s)*\"'\]]|$)", r"\1", out)
        out = out.replace(",,", ",").replace(",.", ".").replace(":,", ":").replace(", ,", ",")
        return lead_ws + out

    def _join_single(self, left, tail, in_table=False):
        l = left.rstrip()
        t = tail.lstrip()
        if not t:
            return l  # dash at the very end: drop it
        if not l:
            return t if in_table else "- " + t
        # inside an open parenthesis only a comma is safe
        if l.count("(") > l.count(")"):
            self.stats["dash -> comma"] += 1
            return l + ", " + t
        # "**Label** — text" -> "**Label**: text"  (label = the whole lead of the line/cell)
        if re.match(r"^(?:(?:[-*+]|\d+[.)])\s+)?\**[^*]{1,60}\**$", l) and re.search(r"\*\*[^*]+\*\*$|\*[^*]+\*$", l) \
                and len(re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", l).split()) <= 8:
            self.stats["dash -> colon (label)"] += 1
            return l + ": " + t
        if l.endswith((":", ";", ",", "(")):
            return l + " " + t
        words_l = l.split()
        words_t = t.split()
        # conjunction / relative clause: comma
        if CONJ_LEADS.match(t):
            self.stats["dash -> comma"] += 1
            return l + ", " + t
        # a short lead-in that opens the line ("Permanent — link the plugin ...")
        sentence_punct = re.compile(r"[.!?;,](?:\s|$|\*)")
        if len(words_l) <= 3 and not sentence_punct.search(l) and not in_table \
                and not re.match(r"^(?:[-*+]|\d+[.)])\s", l):
            self.stats["dash -> colon (lead-in)"] += 1
            return l + ": " + t
        # a list item whose lead is a short term or link: "- [API.md](API.md) — Full API reference"
        m_item = re.match(r"^((?:[-*+]|\d+[.)])\s+)(.*)$", l)
        if m_item and len(m_item.group(2).split()) <= 4 and not sentence_punct.search(m_item.group(2)) \
                and not in_table:
            self.stats["dash -> colon (label)"] += 1
            return l + ": " + t
        if in_table and len(words_l) <= 3:
            self.stats["dash -> colon (table)"] += 1
            return l + ": " + t
        # a list of examples after a noun phrase: colon
        first_sentence = re.split(r"(?<=[.!?])\s+", t, maxsplit=1)[0]
        if not re.search(r"[.!?]$", l) and (
            re.search(r"(following|include[sd]?|namely|such as|three|two|four|five|\d+ \w+)$", l, re.I)
            or (first_sentence.count(",") >= 2 and not COMMA_LEADS.match(t))
        ):
            self.stats["dash -> colon"] += 1
            return l + ": " + t
        if COMMA_LEADS.match(t):
            self.stats["dash -> comma"] += 1
            return l + ", " + t
        # after a complete thought, an independent clause becomes its own sentence
        short_list_lead = bool(re.match(r"^(?:[-*+]|\d+[.)])\s", l)) and len(words_l) < 9
        if (CLAUSE_LEAD.match(t) or (not short_list_lead and self._looks_like_clause(t))) and len(words_t) >= 4 \
                and len(words_l) >= 3 and not in_table and re.search(r"[\w)*`'\"\x00]$", l):
            self.stats["dash -> period"] += 1
            t2 = cap_first(t)
            if not re.search(r"[.!?]$", l):
                return l + ". " + t2
            return l + " " + t2
        self.stats["dash -> comma"] += 1
        return l + ", " + t

    _PRONOUNS = {"it", "this", "that", "they", "we", "you", "he", "she", "there", "these", "those",
                 "everything", "nothing", "everyone", "nobody", "it's", "that's", "there's", "they're",
                 "we're", "you're", "you'll", "it'll", "we'll", "they'll"}
    _NOT_SUBJECT = {"the", "a", "an", "your", "our", "its", "their", "his", "her", "my", "no", "each",
                    "every", "any", "some", "most", "all", "both", "neither", "either", "another",
                    "one", "two", "three", "not", "never", "even", "especially", "including", "like",
                    "such", "as", "because", "since", "though", "although", "unless", "if", "when",
                    "while", "whether", "rather", "instead", "meaning", "namely", "except", "plus",
                    "from", "to", "for", "with", "without", "in", "on", "at", "by", "of", "via",
                    "just", "only", "then", "ideally", "usually", "typically", "often", "mostly",
                    "roughly", "about", "around", "more", "less", "mainly", "partly", "which", "who",
                    "whose", "where", "but", "and", "or", "nor", "so", "yet", "e.g.", "i.e.", "say",
                    "now", "still", "also", "perhaps", "maybe", "again", "here", "up", "down", "out"}
    _AUX = re.compile(r"^(is|are|was|were|has|have|had|does|do|did|can|cannot|can't|could|will|won't|"
                      r"would|should|shouldn't|may|might|must|isn't|aren't|wasn't|doesn't|don't|didn't)$")

    def _looks_like_clause(self, t):
        words = re.findall(r"[A-Za-z][\w'-]*", t)
        if len(words) < 4:
            return False
        first = words[0].lower()
        if first in self._PRONOUNS:
            return True
        if first in self._NOT_SUBJECT or first.endswith("ing") or first[0].isupper() and words[0] != words[0].upper():
            return False
        for w in words[1:6]:
            lw = w.lower()
            if self._AUX.match(lw):
                return True
            if w != lw and w == w.upper():
                continue  # acronyms are not verbs
            if len(lw) >= 5 and re.search(r"(?<!s)s$|ed$", lw) and lw not in ("this", "its", "less", "plus", "minus", "across", "unless", "always", "perhaps", "sometimes", "toward", "towards", "process", "access", "status", "class", "address", "success", "focus", "bonus", "canvas", "basis", "analysis", "series", "versus"):
                return True
        return False

    # ---- emoji / arrows ---------------------------------------------------- #
    def strip_emoji(self, text, kind):
        if not (EMOJI_RE.search(text) or ZWJ_SEQ_RE.search(text)):
            return text
        if kind == "table":
            cells = text.split("|")
            for i, c in enumerate(cells):
                s = c.strip()
                if not s:
                    continue
                if not EMOJI_RE.sub("", ZWJ_SEQ_RE.sub("", s)).strip():
                    mapped = {"\u2705": "Yes", "\u274c": "No", "\u26a0": "Partial", "\u2b55": "Yes",
                              "\U0001f7e2": "Yes", "\U0001f534": "No", "\U0001f7e1": "Partial", "\u2796": "-",
                              "\U0001f6a7": "In progress", "\u2714": "Yes", "\u2716": "No"}
                    key = EMOJI_RE.match(s).group(0).replace("\ufe0f", "")
                    cells[i] = " " + mapped[key] + " " if key in mapped else " "
                    self.stats["emoji (table)"] += 1
                else:
                    # leading decoration only
                    new = re.sub(r"^(\s*)(?:" + ZWJ_SEQ_RE.pattern + "|" + EMOJI_RE.pattern + r")\s*", r"\1", c)
                    if new != c:
                        self.stats["emoji"] += 1
                    cells[i] = new
            return "|".join(cells)
        # leading decoration in headings / list items / bold labels, or trailing decoration
        pat_lead = re.compile(r"^(\s*(?:#{1,6}\s+|(?:[-*+]|\d+[.)])\s+|>\s*)?\**)\s*(?:" + ZWJ_SEQ_RE.pattern + "|" + EMOJI_RE.pattern + r")+\s*")
        new = pat_lead.sub(r"\1", text)
        new = re.sub(r"\s*(?:" + ZWJ_SEQ_RE.pattern + "|" + EMOJI_RE.pattern + r")+\s*$", "", new)
        if kind == "heading" and not re.sub(r"^\s*#+\s*", "", new).strip():
            return text  # a heading that is only a glyph: leave the author's mark
        if new != text:
            self.stats["emoji"] += 1
        return new

    def strip_arrow_decoration(self, text, kind):
        new = re.sub(r"^(\s*(?:[-*+]|\d+[.)])\s+)(?:\u2192|->)\s*", r"\1", text)
        new = re.sub(r"^(\s*#+\s+)(?:\u2192|->)\s*", r"\1", new)
        if new != text:
            self.stats["arrow decoration"] += 1
        return new

    # ---- bold labels ------------------------------------------------------- #
    def unbold_label(self, text):
        # "- **Label:** rest" / "- **Label**: rest" / "- **Label** rest"
        m = re.match(r"^(\s*(?:[-*+]|\d+[.)])\s+)\*\*([^*\n]{1,60}?)(:?)\*\*(:?)\s+(\S.*)$", text)
        if m:
            lead, label, c1, c2, rest = m.groups()
            if len(label.split()) <= 7 and not re.search(r"[.!?]$", label):
                self.stats["bold label"] += 1
                if c1 or c2 or rest[:1].isupper() or rest[:1] in "`\x00":
                    return f"{lead}{label}: {rest}"
                return f"{lead}{label} {rest}"
        # "**Label:** rest" at paragraph start
        m = re.match(r"^(\s*(?:>\s*)?)\*\*([^*\n]{1,60}?)(:?)\*\*(:?)\s+(\S.*)$", text)
        if m and (m.group(3) or m.group(4)):
            lead, label, c1, c2, rest = m.groups()
            if len(label.split()) <= 8:
                self.stats["bold label"] += 1
                return f"{lead}{label}: {rest}"
        return text

    # ---- vocabulary -------------------------------------------------------- #
    _CITATION = re.compile(r"et al\.|arXiv|doi\.org|\bdoi:|\(\d{4}[a-z]?\)\.|Proceedings of|\*[A-Z][^*]{2,40}\d{4}\*")

    def vocabulary(self, text):
        if self.is_changelog or self.in_references or self._CITATION.search(text):
            return text
        # words inside quotation marks are someone else's words: keep them
        quoted = []

        def stash(m):
            quoted.append(m.group(0))
            return "\x01%d\x01" % (len(quoted) - 1)
        text = re.sub(r"\"[^\"\n]{1,200}\"|\u201c[^\u201d\n]{1,200}\u201d", stash, text)
        text = self._vocabulary(text)
        text = re.sub(r"\x01(\d+)\x01", lambda m: quoted[int(m.group(1))], text)
        return text

    def _vocabulary(self, text):
        def swap_word(pat, table):
            def repl(m):
                key = m.group(1).lower() if m.lastindex else None
                if key not in table and None in table:
                    key = None
                if key not in table:
                    return m.group(0)
                self.stats["stock word"] += 1
                return keep_case(m.group(0), table[key])
            return re.compile(r"\b" + pat + r"\b", re.I).sub(repl, text)

        for pat, table in WORD_SWAPS:
            text = swap_word(pat, table)
        for pat, rep in PHRASE_SWAPS:
            rx = re.compile(r"\b" + pat + r"\b", re.I)

            def repl(m, rep=rep):
                self.stats["stock word"] += 1
                out = m.expand(rep) if "\\" in rep else rep
                out = re.sub(r"  +", " ", out)
                if not out and m.group(0)[:1].isupper():
                    # deleted word opened the sentence: capitalise what follows
                    rest = m.string[m.end():]
                    nm = re.match(r"\s*(\w)", rest)
                    if nm:
                        return "\x02"  # marker: capitalise next letter
                return keep_case(m.group(0), out) if out else out
            text = rx.sub(repl, text)
            text = re.sub(r"\x02\s*(\w)", lambda mm: mm.group(1).upper(), text)
        for pat in LEAD_DELETE:
            rx = re.compile(r"(^|[.!?]\s+|:\s+)" + pat + r"(\w?)")

            def repl(m):
                self.stats["stock word"] += 1
                return m.group(1) + m.group(m.lastindex).upper()
            text = rx.sub(repl, text)
        # sales adjective before a noun ("a powerful tool" -> "a tool")
        def sales(m):
            self.stats["sales adjective"] += 1
            det, nxt = m.group(1), m.group(3)
            if det.lower() in ("a", "an"):
                det = keep_case(det, "an" if nxt[:1].lower() in "aeio" else "a")
            return det + " " + nxt
        text = re.sub(r"\b(an?|the|this|its|our|your)\s+" + SALES_ADJ + r"\s+(\w)", sales, text, flags=re.I)
        text = re.sub(r"\b(more|most|very)\s+powerful\b", lambda m: m.group(1) + " capable", text, flags=re.I)
        # double spaces / stray spaces left by deletions
        text = re.sub(r"(?<=\S) {2,}(?=\S)", " ", text)
        text = re.sub(r"\s+([,.;:!?])(?=[\s)*\"'\]]|$)", r"\1", text)
        return text

    def kill_sentences(self, text):
        for pat in SENTENCE_KILL:
            rx = re.compile(r"(^|\s*)" + pat + r"\s*(\w?)", re.I)

            def repl(m):
                self.stats["chat residue"] += 1
                nxt = m.group(m.lastindex)
                pre = m.group(1)
                if nxt:
                    return (pre if pre.strip() == "" and pre != "" else pre) + (nxt.upper() if not pre.strip() and (m.start() == 0 or text[:m.start()].rstrip().endswith(('.', '!', '?', ':'))) else nxt)
                return pre.rstrip() if pre else ""
            text = rx.sub(repl, text)
        return text

    # ---- headings ---------------------------------------------------------- #
    _FUNC_WORDS = (r"\b(?:the|a|an|of|to|in|on|for|with|and|or|by|from|at|as|is|are|was|were|that|this|into|via|"
                   r"using|our|your|its|their|use|see|run|like|than|about|through|under|over|between|each|every|"
                   r"any|all|some|most|many|both|when|while|if|but|so|then|these|those|new|own|per|vs|called|"
                   r"named|inside|within|without|against|toward|towards|across|behind|before|after|during) ")

    def _proper_noun_like(self, word):
        """True when `word` shows up capitalized after an ordinary lowercase function word."""
        rx = re.compile(self._FUNC_WORDS + re.escape(word) + r"\b")
        return bool(rx.search(self.body_prose) or rx.search(CORPUS_TEXT))

    def sentence_case_heading(self, text):
        m = re.match(r"^(\s*#+\s+)(.*?)(\s*#*\s*)$", text)
        if not m:
            return text
        lead, title, trail = m.groups()
        tokens = title.split(" ")
        out = []
        changed = False
        eligible = 0
        new_unit = True
        in_link = 0
        for tok in tokens:
            if not tok:
                out.append(tok)
                continue
            if in_link > 0 or tok.startswith("["):
                in_link += tok.count("[") - tok.count("]")
                out.append(tok)
                continue
            if re.match(r"^[\d.]+[.:)]?$|^#?\d+[.:]?$|^[A-Z]?[\d.]+[A-Za-z]?[.:]?$", tok) or tok in ("-", "&", "/", "vs", "vs."):
                if new_unit and any(re.search(r"[A-Za-z]", o) for o in out):
                    new_unit = False  # "rubric: 6 critical tests" - the number starts the unit
                out.append(tok)
                if tok.endswith(":"):
                    new_unit = True
                continue
            core = re.match(r"^([^\w]*)([A-Z][a-z]+(?:'[a-z]+)?)([^\w]*)$", tok)
            hyph = re.match(r"^([^\w]*)([A-Z][a-z]+(?:-[A-Z]?[a-z]+)+)([^\w]*)$", tok)
            if new_unit:
                if hyph and not core:
                    # "Scope-Bounded critique" -> "Scope-bounded critique" (only the later parts)
                    pre, word, post = hyph.groups()
                    parts = word.split("-")
                    ok = True
                    for part in parts[1:]:
                        if not part[:1].isupper():
                            continue
                        lowp = part.lower()
                        cap_mid = self._proper_noun_like(part)
                        if cap_mid or (lowp not in CORPUS_LOWER and lowp not in KNOWN_WORDS):
                            ok = False
                    if ok and any(p[:1].isupper() for p in parts[1:]):
                        tok = pre + parts[0] + "-" + "-".join(p.lower() for p in parts[1:]) + post
                        changed = True
                        eligible += 1
                out.append(tok)
                new_unit = tok.endswith(":")
                continue
            if tok.endswith(":"):
                new_unit = True
            if hyph and not core:
                pre, word, post = hyph.groups()
                parts = word.split("-")
                ok = True
                for part in parts:
                    if not part[:1].isupper():
                        continue
                    lowp = part.lower()
                    if lowp in SMALL_WORDS:
                        continue
                    cap_mid = self._proper_noun_like(part)
                    known = lowp in CORPUS_LOWER or lowp in KNOWN_WORDS
                    if cap_mid or not known:
                        ok = False
                if not ok:
                    return text
                eligible += 1
                out.append(pre + word.lower() + post)
                changed = True
                continue
            if not core:
                out.append(tok)
                continue
            pre, word, post = core.groups()
            low = word.lower()
            if low in SMALL_WORDS:
                out.append(pre + low + post)
                changed = changed or low != word
                continue
            eligible += 1
            cap_mid = self._proper_noun_like(word)
            known = low in CORPUS_LOWER or low in KNOWN_WORDS or re.search(r"\b" + re.escape(low) + r"\b", self.body_prose)
            if cap_mid or not known:
                return text  # a proper noun or an unknown word: leave the heading alone
            out.append(pre + low + post)
            changed = True
        if eligible < 1 or not changed:
            return text
        self.stats["heading case"] += 1
        return lead + " ".join(out) + trail

    # ---- driver ------------------------------------------------------------ #
    def process(self, text):
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = text.split("\n")
        start = 0
        if lines and lines[0].strip() == "---":
            for j in range(1, min(len(lines), 80)):
                if lines[j].strip() in ("---", "..."):
                    start = j + 1
                    break
        front = lines[:start]
        blocks = unwrap(lines[start:])
        # body prose for heading-case decisions
        self.body_prose = "\n".join(re.sub(r"`[^`]*`", "", b[1]) for b in blocks if b[0] in ("para", "list", "quote", "table"))
        hr_count = sum(1 for b in blocks if b[0] == "hr")
        out = list(front)
        for kind, line in blocks:
            if kind in ("code", "html", "linkdef", "setext", "blank"):
                out.append(line)
                continue
            if kind == "hr":
                if hr_count >= 4 and not self.is_rulebook and not self.is_changelog:
                    self.stats["horizontal rule"] += 1
                    continue
                out.append(line)
                continue
            if kind == "table" and re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", line):
                out.append(line)
                continue
            if kind == "heading":
                hm = re.match(r"^\s*(#+)\s*(.*)$", line)
                level, title = len(hm.group(1)), hm.group(2)
                if re.search(r"\b(references|bibliography|citations|works cited)\b", title, re.I):
                    self.in_references = level
                elif self.in_references and level <= self.in_references:
                    self.in_references = False
            out.append(self.process_line(line, kind))
        result = "\n".join(out)
        result = re.sub(r"\n{3,}", "\n\n", result)
        if not result.endswith("\n"):
            result += "\n"
        return result

    def process_line(self, l, kind):
        if UNWRAP_ONLY:
            return l
        if self.is_rulebook and kind in ("quote", "table"):
            return l  # examples of AI text: must stay as written
        if self.is_rulebook and '"' in l:
            return l  # quoted phrases under discussion
        indent = re.match(r"^\s*", l).group(0)
        prot = Protector()
        t = prot.protect(l[len(indent):])
        t = self.straight_quotes(t)
        t = self.strip_emoji(t, kind)
        t = self.strip_arrow_decoration(t, kind)
        t = self.fix_dashes(t, kind)
        if not self.is_rulebook:
            if not self.is_changelog:
                t = self.unbold_label(t)
            if not self.is_fixture:
                t = self.kill_sentences(t)
                t = self.vocabulary(t)
            if kind == "heading" and not self.is_changelog and not self.is_fixture:
                t = self.sentence_case_heading(t)
        if kind != "table":
            t = re.sub(r"(?<=\S)[ \t]{2,}(?=\S)", " ", t)
        t = re.sub(r"\(\s+", "(", t)
        t = re.sub(r"\s+\)", ")", t)
        t = prot.restore(t)
        t = indent + t
        if t != l:
            self.stats["lines changed"] += 1
        return t


# --------------------------------------------------------------------------- #


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    src, dst = sys.argv[1], sys.argv[2]
    report_path = None
    if "--report" in sys.argv:
        report_path = sys.argv[sys.argv.index("--report") + 1]
    report = {}
    total = Counter()
    build_corpus(src)
    for dp, dn, fn in os.walk(src):
        dn[:] = sorted(d for d in dn if d not in ("node_modules", ".git", "__pycache__"))
        for f in sorted(fn):
            if not f.lower().endswith(".md"):
                continue
            sp = os.path.join(dp, f)
            rel = os.path.relpath(sp, src)
            with open(sp, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            h = Humanizer(rel)
            new = h.process(text)
            op = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(op), exist_ok=True)
            with open(op, "w", encoding="utf-8") as fh:
                fh.write(new)
            report[rel] = dict(h.stats)
            total.update(h.stats)
    if report_path:
        with open(report_path, "w", encoding="utf-8") as fh:
            json.dump({"total": dict(total), "files": report}, fh, indent=2, ensure_ascii=False)
    print("files:", len(report))
    for k, v in sorted(total.items(), key=lambda kv: -kv[1]):
        print(f"  {k:28} {v}")


if __name__ == "__main__":
    main()
