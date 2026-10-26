n,a,b=map(int,input().split())
S = input()
check = a+b
rank_b = 0
cnt = 0
for i in range(len(S)):
    if S[i] == 'a':
        if cnt<check:
            cnt+=1
            print('Yes')
        else:
            print('No')
    elif S[i] == 'b':
        rank_b += 1
        if cnt<check and rank_b<=b:
            cnt+=1
            print('Yes')
        else:
            print('No')
    else:
        print('No')