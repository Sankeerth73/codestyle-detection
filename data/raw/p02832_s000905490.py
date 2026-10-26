import sys
read = sys.stdin.buffer.read
readline = sys.stdin.buffer.readline
readlines = sys.stdin.buffer.readlines
sys.setrecursionlimit(500000)

n = int(readline())
a = list(map(int, read().split()))
ans = 0
cnt = 1
for a_ in a:
    if a_ == cnt:
        cnt += 1
    else:
        ans += 1


print(ans if ans != n else -1)
