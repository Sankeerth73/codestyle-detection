N=int(input())

X = int(str(N)[0])
Y = int(str(N)[-1])
L = len(str(N))
if L==1:
    print(N)
else:
    M = N//10 - X*(10**(L-2)) + 1
    D = [[0]*10 for i in range(10)]
    for i in range(1,10):
        for j in range(1,10):
            if i==j:
                D[i][j]+=1
            for k in range(2,L):
                D[i][j]+=10**(k-2)
            if i<X:
                D[i][j]+=10**(L-2)
            elif i==X:
                if j<=Y:
                    D[i][j]+=M
                else:
                    D[i][j]+=M-1
    ans=0
    for i in range(1,10):
        for j in range(1,10):    
            ans+=D[i][j]*D[j][i]
    #print(D[1][2])
    print(ans)