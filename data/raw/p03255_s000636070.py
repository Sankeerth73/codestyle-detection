I=lambda:map(int,input().split())
N,X=I()
w=[0]
for i in I():w+=[w[-1]+i]
print(min(5*w[N]+k*X+sum(2*w[j]for j in range(N-k*2,0,-k))for k in range(1,N+1))+N*X)