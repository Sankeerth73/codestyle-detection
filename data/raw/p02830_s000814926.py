N  = int(input())
S,T= input().split()
a = S[0]+T[0]
for i in range(1,N):
  a += S[i] + T[i]
print(a)