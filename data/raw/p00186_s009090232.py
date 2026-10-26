import sys
readline = sys.stdin.readline
write = sys.stdout.write
def solve():
    ipt = readline()
    if ipt == "0\n":
        return False
    q1, b, c1, c2, q2 = map(int, ipt.split())
    for p1 in range(q2, 0, -1):
        b1 = b - p1*c1
        if b1 < 0:
            continue
        p2 = b1 // c2
        if p1 + p2 >= q1:
            write("%d %d\n" % (p1, p2))
            break
    else:
        write("NA\n")
    return True
while solve():
    ...

