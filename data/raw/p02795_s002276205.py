H = int(input())
W = int(input())
N = int(input())
M = max(H, W)
if N % M == 0:
  print(N // M)
else:
  print((N // M) + 1)
