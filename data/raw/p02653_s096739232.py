N,A,B=map(int,input().split())
mod=10**9+7

A,B=min(A,B),max(A,B)

data=[0]*B
data[0]=1
for i in range(1,B):
    data[i]=(data[i-1]+sum(data[i-1-k] for k in range(A,i)))%mod

#print(data)

dp=[0]*(N+1)
dp[0]=1
imos=[0]*(N+1)
imos[0]=1

for i in range(1,N+1):
    if i!=N:
        for j in range(1,min(i,B)):
            #dp[i]+=sum(dp[i-j-k]*data[j-1] for k in range(1,min(A,i-j+1)))
            R=i-j-1
            L=i-j-min(A,i-j+1)
            if R>L:
                if L>-1:
                    dp[i]+=(imos[R]-imos[L])*data[j-1]
                else:
                    dp[i]+=imos[R]*data[j-1]
                dp[i]%=mod
        if B>i:
            dp[i]+=data[i]
            dp[i]%=mod
    else:
        for j in range(B):
            #dp[i]+=sum(dp[i-j-k]*data[j] for k in range(1,min(A,i-j+1)))
            R=i-j-1
            L=i-j-min(A,i-j+1)
            if R>L:
                if L>-1:
                    dp[i]+=(imos[R]-imos[L])*data[j]
                else:
                    dp[i]+=imos[R]*data[j]
                dp[i]%=mod
        #print(dp[i])
        #dp[i]+=sum(dp[i-k] for k in range(1,A))
    imos[i]=dp[i]
    imos[i]+=imos[i-1]
    imos[i]%=mod


#print(dp)
print((pow(2,N,mod)-dp[N])%mod)