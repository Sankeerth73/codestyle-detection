# -*- coding: utf-8 -*-
# python template for atcoder1
import sys
sys.setrecursionlimit(10**9)
input = sys.stdin.readline


def isdigit(x):
    return '0' <= x <= '9'


def solve():
    W, H = map(int, input().split())
    if W == 0:
        exit()
    grid = [[v for v in input()[:-1]] for _ in range(H)]
    dp = [[-1]*W for _ in range(H)]

    max_val = 0
    for row in range(H):
        for col in range(W):
            if isdigit(grid[row][col]):
                if row > 0 and col > 0:
                    cand = max(dp[row-1][col], dp[row][col-1], 0)
                elif row == 0 and col == 0:
                    cand = 0
                elif row == 0:
                    cand = max(dp[row][col-1], 0)
                elif col == 0:
                    cand = max(dp[row-1][col], 0)

                dp[row][col] = cand*10+int(grid[row][col])

                max_val = max(max_val, dp[row][col])

    print(max_val)


while True:
    solve()

