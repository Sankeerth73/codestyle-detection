#!/usr/bin/env python3
# Bitset 1 - Bit Operation 2


def run():
    a, b = [int(i) for i in input().split()]
    fmt = "{:032b}"
    mask = ~(1 << 32)

    print(fmt.format((a & b) & mask))
    print(fmt.format((a | b) & mask))
    print(fmt.format((a ^ b) & mask))


if __name__ == '__main__':
    run()

