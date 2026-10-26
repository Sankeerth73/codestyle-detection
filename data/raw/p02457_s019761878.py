def main():

    q = int(input())
    s = set()

    for _ in range(q):
        para = [int(a) for a in input().split()]

        if para[0] == 0:
            s.add(para[1])
            print(len(s))
        elif para[0] == 1:
            if para[1] in s:
                print("1")
            else:
                print("0")
        elif para[0] == 2:
            s.discard(para[1])
        elif para[0] == 3:

            if len(s) > (para[2] - para[1]):
                for i in range(para[1], para[2] + 1):
                    if i in s:
                        print(i)
            else:
                s = sorted(s)
                for e in s:
                    if para[1] <= e <= para[2]:
                        print(e)
                s = set(s)
main()

