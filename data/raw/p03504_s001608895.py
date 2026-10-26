from collections import defaultdict

d = defaultdict(lambda:defaultdict(lambda:0))

N,C = map(int,input().split(" "))
for i in range(N):
    s,t,c = map(int,input().split(" "))
    d[s][c] += 1
    d[t][c] -= 1

using = [0]*C
ma = 0

for i in sorted(d.keys()):
    e = d[i]
    #print(e)
    ekeys = e.keys()
    for j in ekeys:
        if e[j] == 1:
            using[j-1] = 1
    ma = max(ma,sum(using))
    #print(ma)
    for j in ekeys:
        if e[j] == -1:
            using[j-1] = 0

print(ma)

#   時刻tに1個以上のイベントがあるならば
#       録画を開始する
#       録画しているデッキの数を数える
#       録画を終了する