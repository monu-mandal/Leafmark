"""Pure ranking functions; design matches the slide deck, not its illustrative scores."""
import re
import hashlib
import numpy as np

STOP = set("a an the on in to of and or for from it is was were through at with by as that this i me my about book story scene".split())
# Explicit local-demo synonym normalization, not a neural embedding.
ALIASES = {"snowy":"snow", "snowfall":"snow", "mountains":"mountain", "mountainous":"mountain",
           "peaks":"mountain", "peak":"mountain", "himalayas":"mountain", "mysterious":"mystery",
           "journey":"travel", "travels":"travel", "trek":"travel", "hiking":"travel",
           "letter":"mail", "letters":"mail", "train":"rail", "trains":"rail", "boats":"boat",
           "sunrise":"dawn", "stars":"star", "space":"cosmos", "starship":"cosmos"}
def tokens(s):
    return [ALIASES.get(w,w) for w in re.findall(r"[\w]+",s.casefold()) if w not in STOP]

def passages(text, size=150, overlap=30):
    words = text.split()
    if not words:
        return []
    return [" ".join(words[i:i+size]) for i in range(0,len(words),size-overlap) if i==0 or i+overlap<len(words)]

def unit(v):
    v = np.asarray(v, dtype=np.float32)
    norm = np.linalg.norm(v)
    return v / norm if norm else v

def hash_embedding(text):
    v = np.zeros(384, dtype=np.float32)
    for t in tokens(text):
        digest = hashlib.blake2b(t.encode(), digest_size=8).digest()
        v[int.from_bytes(digest, "big") % 384] += 1
    return unit(v)

def cosine(a, b):
    return float(np.clip(np.dot(unit(a), unit(b)), -1, 1))

def exact_bonus(query, book):
    q = query.strip().casefold()
    title = book["title"].casefold()
    searchable = " ".join(book[k] for k in ("title","author","genre","description")).casefold()
    if q == title:
        return 0.45
    if q and q in searchable:
        return 0.25
    qt = set(tokens(query))
    return 0.12 * len(qt.intersection(tokens(searchable))) / max(1,len(qt))

def collaborative_scores(history, other_histories):
    """Weighted implicit-feedback neighbor votes using Jaccard similarity."""
    scores, total = {}, 0.0
    for other in other_histories:
        union = history | other
        sim = len(history & other) / len(union) if union else 0
        if not sim:
            continue
        total += sim
        for candidate in other - history:
            scores[candidate] = scores.get(candidate,0.0) + sim
    return {key: value / total for key,value in scores.items()} if total else {}

def hybrid_score(similarity, collaborative):
    return 0.65 * max(0, similarity) + 0.35 * collaborative
