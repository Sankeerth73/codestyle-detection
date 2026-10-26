a,b,c = map(int,input().split())
d = a % b
for i in range(2,101):
  cur = a * i % b
  if cur == c:
    print('YES')
    break
  elif cur == d:
    print('NO')
    break