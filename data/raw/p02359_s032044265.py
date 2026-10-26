# -*- coding: utf-8 -*-
"""
Cumulative Sum - The Maximum Number of Customers
http://judge.u-aizu.ac.jp/onlinejudge/description.jsp?id=DSL_5_A&lang=jp

"""
import sys


def solve(events):
    ans, customer = 0, 0
    for _, e in events:
        customer += e
        ans = max(ans, customer)
    return ans


def main(args):
    N, T = map(int, input().split())
    events = []
    for _ in range(N):
        l, r = map(int, input().split())
        events.append((l, 1))
        events.append((r, -1))
    ans = solve(sorted(events))
    print(ans)


if __name__ == '__main__':
    main(sys.argv[1:])

