import math,re
SUBJECTS={"fox":("fox","red fox","vulpes vulpes"),"wolf":("wolf","gray wolf","grey wolf","canis lupus"),"dog":("dog","domestic dog","canis familiaris"),"bear":("bear","brown bear","ursus arctos"),"deer":("deer","stag","doe","cervid")}
ALIASES={"fox":("foxes",),"wolf":("wolves",),"dog":("dogs",),"bear":("bears",),"deer":("deers",)}
def cosine(a,b):
    if len(a)!=len(b) or not a: raise ValueError("Embedding dimensions differ or are empty")
    den=math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
    return sum(x*y for x,y in zip(a,b))/den if den else 0.0
def expected_subject(text):
    lower=text.lower()
    found=[]
    for subject,terms in SUBJECTS.items():
        terms=terms+ALIASES.get(subject,())
        if any(re.search(r"\b"+re.escape(t)+r"\b",lower) for t in terms): found.append(subject)
    return found[0] if len(found)==1 else None
def subject_compatible(expected,actual):
    if not expected: return True
    low=actual.lower()
    return any(re.search(r"\b"+re.escape(term)+r"\b",low) for term in SUBJECTS[expected]+ALIASES.get(expected,()))
def guard(post_text,metadata,score,min_confidence,min_similarity):
    expected=expected_subject(post_text)
    if expected and not subject_compatible(expected,metadata.subject):
        return False,f"Subject mismatch: article expects {expected}; image is tagged {metadata.subject}."
    if metadata.confidence<min_confidence: return False,f"Low tag confidence ({metadata.confidence:.2f} < {min_confidence:.2f}); human review needed."
    if score<min_similarity: return False,f"Similarity below threshold ({score:.3f} < {min_similarity:.3f})."
    return True,"Passed subject, confidence, and similarity checks."
