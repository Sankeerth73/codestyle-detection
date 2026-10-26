import sys
for x1, y1, x2, y2, x3, y3, x4, y4 in (map(lambda x: int(float(x)*100000), l.split()) for l in sys.stdin.readlines()):
    if (x2-x1)*(x4-x3) + (y4-y3)*(y2-y1) == 0:
        print("YES")
    else:
        print("NO")
