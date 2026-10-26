H, W = map(int, input().split())
lists = [list(map(str, input())) for i in range(H)]

# 下、右、上、左、右下、右上、左下、左上
dh = [1, 0, -1, 0, 1, -1, 1, -1]
dw = [0, 1, 0, -1, 1, 1, -1, -1]

for i in range(H):
    for j in range(W):
        if lists[i][j] == "#":
            continue

        count = 0

        for k in range(8):
            nh = i + dh[k]
            nw = j + dw[k]

            if nh < 0 or H <= nh or nw < 0 or W <=nw:
                continue

            if lists[nh][nw] == "#":
                count += 1

        lists[i][j] = str(count)

for i in range(H):
    print("".join(lists[i]))
