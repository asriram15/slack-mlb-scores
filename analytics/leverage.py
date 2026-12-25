"""Neutral-team leverage estimate. Probabilities are modeling assumptions."""
from functools import lru_cache
from random import Random
from statistics import mean

cache = lru_cache(None)
# Bits 1, 2, 4 represent first, second, third. Outcomes are (chance, outs, bases, runs).
@cache
def outcomes(o, b):
    first, second, third = (int(bool(b & k)) for k in (1, 2, 4))
    dp = .105 if first and o < 2 else 0
    sac = .11 if third and o < 2 else 0
    # Fielder's choice and ordinary outs are approximated as holding runners.
    result = [(.680-dp-sac, o+1, b, 0),
              (.095, o, b | ((b+1) & 7), int(b == 7)),
              (.004, o, 4, first+second+third),
              (.031, o, 0, first+second+third+1)]
    if dp:
        result.append((dp, o+2, b-1, int(o == 0 and third)))
        if o == 0 and third:
            result[-1] = (dp, 2, b & 2, 1)
    if sac:
        result.append((sac, o+1, b-4, 1))
    # Singles and doubles. More aggressive advancement with two outs.
    score_second = (.82 if o == 2 else .60) if second else 1
    take_third = .30 if first else 0
    result.extend([
        (.145*(1-score_second), o, 5+2*first, third),
        (.145*score_second*(1-take_third), o, 1+2*first, second+third),
        (.145*score_second*take_third, o, 5, second+third),
    ])
    score_first = (.65 if o == 2 else .40) if first else 1
    result.extend([(.045*score_first, o, 2, first+second+third),
                   (.045*(1-score_first), o, 6, second+third)])
    return tuple(x for x in result if x[0])

@cache
def runs(o, b, left=24):
    """Remaining half-inning runs, capped at 12 over at most 24 appearances."""
    if o >= 3 or not left:
        return (1.,)
    dist = [0.] * 13
    for p, no, nb, scored in outcomes(o, b):
        for n, prob in enumerate(runs(no, nb, left-1)):
            dist[min(12, n+scored)] += p*prob
    return dist

@cache
def win(half, lead, o, b):
    """Home win probability. Half 0 is top first. Future tied extras are symmetric."""
    if half >= 17 and lead > 0:
        return 1.
    if half >= 19 and o == 3:
        return float(lead > 0) if lead else .5
    if o == 3:
        if half == 17 and lead:
            return float(lead > 0)
        return win(half+1, lead, 0, 2 if half >= 17 else 0)
    sign = 1 if half % 2 else -1
    return sum(p*win(half, lead+sign*n, 3, 0) for n,p in enumerate(runs(o,b)))

@cache
def swing(half, lead, o, b):
    before = win(half, lead, o, b)
    sign = 1 if half % 2 else -1
    return sum(p*abs(win(half, lead+sign*r, no, nb)-before)
               for p,no,nb,r in outcomes(o,b))

@cache
def scale():
    """Normalize against simulated regular-season plate appearances."""
    rng = Random(2024)
    values = []
    for _ in range(5000):
        lead = 0
        for half in range(40):
            if half >= 17 and lead > 0:
                break
            o, b = 0, 2 if half >= 18 else 0
            while o < 3:
                values.append(swing(min(half, 18+half%2), lead, o, b))
                x = rng.random()
                for p,no,nb,r in outcomes(o,b):
                    x -= p
                    if x <= 0:
                        break
                o,b = no,nb
                lead += r if half%2 else -r
                if half >= 17 and lead > 0:
                    break
            if half >= 17 and half%2 and lead:
                break
    return mean(values)

def estimate(inning, bottom, home_lead, outs, bases):
    if inning < 1 or outs not in range(3) or bases not in range(8):
        raise ValueError('Invalid game state')
    half = 2*(min(10, inning)-1)+int(bottom)
    return swing(half, home_lead, outs, bases)/scale()
