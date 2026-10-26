s = input()
like = 753
ans = 10**10
for i in range(len(s)-3+1):
    s2 = ""
    for j in range(3):
        s2 += s[i+j]
    d = int(s2)
    diff = abs(like-d)
    ans = min(ans,diff)
print(ans)