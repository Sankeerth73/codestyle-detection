H, W, N = map(int, input().split())
XY = [list(map(int, input().split())) for i in range(N)]
n = 0
XY.sort()
for x, y in XY:
    if x - n == y:
        n += 1
    elif x - n < y:
        continue
    else:
        print(x-1)
        exit()
print(H)
