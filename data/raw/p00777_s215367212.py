from heapq import heappush, heappop
def dijkstra(s):
    d = [float("inf") for i in range(n)]
    d[s] = 0
    q = [(0,s)]
    while q:
        dx,x = heappop(q)
        for y,c in v[x]:
            if f[y] > 1:
                if dx+c < d[y]:
                    d[y] = dx+c
                    heappush(q,(d[y],y))
    return [-1 if d[i] == float("inf") else d[i] for i in range(n)]

while 1:
    n = int(input())
    if n == 0:
        break
    p = list(map(int,input().split()))
    d = list(map(int,input().split()))
    v = [[] for i in range(n)]
    edge = [None for i in range(n-1)]
    f = [0 for i in range(n)]
    for i in range(1,n):
        j = p[i-1]-1
        c = d[i-1]
        edge[i-1] = [j,i]
        v[i].append((j,c))
        v[j].append((i,c))
        f[i] += 1
        f[j] += 1
    ans = 0
    for x in range(n-1):
        i,j = edge[x]
        if f[i] == 1 or f[j] == 1:
            ans += d[x]
        else:
            ans += 3*d[x]
    dist = dijkstra(0)
    md = max(dist)
    l = dist.index(md)
    dist = dijkstra(l)
    m = max(dist)
    print(ans-m)

