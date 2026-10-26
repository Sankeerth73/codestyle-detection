while 1:
    N, H = map(int, input().split())
    if N == H == 0:
        break
    s = set()
    for i in range(H):
        c, a, b = input().split(); a = int(a)-1; b = int(b)-1
        if c == "xy":
            s.update((a, b, i) for i in range(N))
        if c == "xz":
            s.update((a, i, b) for i in range(N))
        if c == "yz":
            s.update((i, a, b) for i in range(N))
    print(N**3 - len(s))

