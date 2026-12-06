"""Deterministic, extractive study generator for use without an API key."""
import random
import re
from collections import Counter
from .ai import terms, verify_kit

def sentence_rows(chunks):
    result, seen = [], set()
    for c in chunks:
        for raw in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|[\r\n]+",c["text"]):
            line = raw.strip()
            if len(line.split()) >= 5 and line not in seen:
                seen.add(line)
                result.append((c["id"],line))
    return result or [(chunks[0]["id"],chunks[0]["text"])]

def title_for(sentence):
    match = re.match(r"^(.{4,75}?)\s+(?:is |are |draws |describes |carries |distributes |selects |obtains |prevents |applies |uses |refers |compares |compare |can |must |lets )",sentence,re.I)
    if match:
        label = match[1].strip()
        if not re.search(r"[,?!;]"," ".join(label.split()[:5])) and len(label.split()) <= 9:
            return label
    t = sentence.split()
    return " ".join(t[:min(4,len(t))]).rstrip(".,:;!?")

def demo_kit(chunks, settings):
    rows = sentence_rows(chunks)
    selected, seen = [], set()
    for c in chunks:
        if " · " in c["label"]:
            topic=c["label"].split(" · ",1)[1]
            best=next((line for source,line in rows if source==c["id"] and line!=topic),None)
            if best and topic.lower() not in seen:
                selected.append((topic,c["id"],best));seen.add(topic.lower())
    for source, line in (() if len(selected)>=5 else rows):
        topic = title_for(line)
        if topic.lower() not in seen:
            selected.append((topic,source,line))
            seen.add(topic.lower())
    wanted = {"beginner":6,"intermediate":9,"advanced":12}[settings.level]
    # Sample across the full ordered source rather than taking only the beginning.
    def spread(xs,n):
        if len(xs) <= n: return xs
        return [xs[round(i*(len(xs)-1)/(n-1))] for i in range(n)]
    concepts = []
    for topic,source,line in spread(selected,wanted):
        rest = [s for i,s in rows if i == source and s != line and s != topic and (" · " in chunks[source-1]["label"] or bool(set(terms(topic)) & set(terms(s))))]
        examples = [s for i,s in rows if i == source and s.lower().startswith(("for example","example")) and (" · " in chunks[source-1]["label"] or bool(set(terms(topic)) & set(terms(s))))]
        concepts.append(dict(topic=topic,definition=line,points=([s for s in rest if s not in examples] or [line])[:2],example=(examples or [""])[0],source=source))
    cards = [dict(front="What do the notes say about "+c["topic"]+"?",back=c["definition"],source=c["source"]) for c in concepts]
    definitions = [dict(term=c["topic"],meaning=c["definition"],source=c["source"]) for c in concepts]
    related = []
    # Give each topic a first turn before adding more questions about any one topic.
    for i in range(3):
        for c in concepts:
            claims = list(dict.fromkeys([c["definition"], *c["points"]]))
            if i < len(claims) and claims[i] not in {r[2] for r in related}:
                related.append((c["topic"], c["source"], claims[i]))
    quiz, made = [], set()
    rng = random.Random(119)
    templates = {
        "easy":["Which statement about {topic} appears in the lecture?","Which key detail is stated about {topic}?", "Which note should you keep for {topic}?"],
        "medium":["Which statement correctly matches {topic} in the notes?","Which claim should be used to revise {topic}?","Which source claim supports an answer about {topic}?"],
        "hard":["Which statement would you cite to defend an explanation of {topic}?","Which option most directly supports a short answer about {topic}?","Which statement should survive a fact-check about {topic} against the lecture?"]
    }[settings.difficulty]
    for k in range(settings.count):
        topic,source,line = related[k % len(related)]
        if len(related) < 7 or k >= len(related) * 2:
            words = line.split()
            pos = (k // len(related) + k) % len(words)
            end = min(pos+min(1+k//len(related)%3, len(words)-pos),len(words))
            answer = " ".join(words[pos:end])
            fragment = " ".join(words[:pos]+["____"]+words[end:])
            q = f'Complete this source excerpt: “{fragment}”'
            if q.casefold() in made:
                q = f'For {topic}, fill in the blank in excerpt {k+1}: “{fragment}”'
            distract = ["No such term", "Not specified", "None of these words"]
        else:
            answer = line
            q = templates[(k//len(related))%len(templates)].format(topic=topic)
            if q.casefold() in made:
                q = f'Which statement about {topic} contains the source detail “{" ".join(line.split()[-3:])}”?'
            if q.casefold() in made:
                q = f'Which excerpt matches fact {k+1} about {topic}?'
            distract = list(dict.fromkeys(r[2] for r in related if r[0]!=topic and r[2]!=answer))[:3]
            distract.extend(x for x in ["The lecture gives no information about this topic.","The notes state the opposite.","This topic is not covered."] if x not in distract)
        made.add(q.casefold())
        opts = [answer,*distract[:3]]
        rng.shuffle(opts)
        quiz.append(dict(question=q,options=opts,correct=opts.index(answer),explanation=line,topic=topic,source=source))
    exam = []
    for tier, task, count in [(2,"State one key fact about",3),(5,"Explain the lecture's treatment of",3),(10,"Write a structured answer on",2)]:
        for c in spread(concepts,count) if count>1 else concepts[:1]:
            phrases = list(dict.fromkeys([c["definition"],*c["points"],c["example"]]))
            phrases = [s for s in phrases if s]
            exam.append(dict(tier=tier,question=f'{task} {c["topic"]}.',
                             answer="\n\n".join(phrases[:1] if tier==2 else phrases),source=c["source"]))
    # Separate extractive strategies: key term highlights, topic synopsis, and source detail.
    quick = [f'{c["topic"]}: {c["definition"]}' for c in spread(concepts,3)]
    standard = [f'{c["topic"]}: '+ " ".join(dict.fromkeys([c["definition"],*c["points"][:1]])) for c in concepts]
    detailed = [f'Source {source}: {line}' for source,line in spread(rows,26)]
    source_text = " ".join(c["text"] for c in chunks)
    formulas = list(dict.fromkeys(x.strip() for x in re.findall(r"[A-Za-z][A-Za-z0-9_() ,]{0,48}\s=\s[^.\n]{1,100}",source_text) if x.strip()))[:5]
    kit = dict(quick=quick,standard=standard,detailed=detailed,concepts=concepts,definitions=definitions,cards=cards,quiz=quiz,exam=exam,
        sheet=dict(topics=[c["topic"] for c in concepts[:6]],points=[c["definition"] for c in concepts[:4]],formulas=formulas,
                   remember=[line for _,line in spread(rows,3)],questions=[x["question"] for x in exam if x["tier"]==10]))
    verify_kit(kit,chunks,settings)
    return kit
