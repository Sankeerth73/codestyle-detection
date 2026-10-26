import math
a, b, x = map(int,input().split())
ans = 0

if a < b:
    ans = math.ceil(x/1000)* a
    print(ans)
elif a >= b*2:
    print(math.ceil(x/500)*b)
else:
    ans = (x // 1000)*a
    if (x % 1000) > 500:
        ans += a
    elif x % 1000 == 0:
        pass
    else:
        ans += b
    print(ans)
