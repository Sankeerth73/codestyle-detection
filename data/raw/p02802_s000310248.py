N,M = map(int,input().split())
ps = [input().split() for i in range(M)]
from collections import defaultdict
acs = set()
penas = defaultdict(lambda: 0)
for p,s in ps:
    if p in acs: continue
    if s=='AC':
        acs.add(p)
    else:
        penas[p] += 1

pena = 0
for p in acs:
    pena += penas[p]
print(len(acs), pena)