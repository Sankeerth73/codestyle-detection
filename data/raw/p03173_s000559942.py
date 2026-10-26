from sys import stdin
import sys
import math
from functools import reduce
import functools
import itertools
from collections import deque,Counter
from operator import mul
import copy
# ! /usr/bin/env python
# -*- coding: utf-8 -*-
import heapq
sys.setrecursionlimit(10**6)

N = int(input())
a = [0] + list(map(int, input().split())) + [0]
INF = float("inf")

sum_a = list(itertools.accumulate(a))

dp = [[INF]*(N+5) for i in range(N+5)]
for i in range(1,N+1):
    dp[i][i+1] = 0

for k in range(2,N+1):
    for l in range(1,N-k+2):
        r = l + k
        for i in range(r-l-1):
            w1 = sum_a[l+i] - sum_a[l-1]
            w2 = sum_a[r-1] - sum_a[l+i]
            dp[l][r] = min(dp[l][r], dp[l][l+i+1] + dp[l+i+1][r] + w1 + w2)

print(dp[1][N+1])


