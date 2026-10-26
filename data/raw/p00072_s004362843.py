while 1:
  n=int(input())
  if not n:break
  X={0}
  Y=set(range(n))-X
  s=0
  l=[tuple(map(int,input().split(","))) for _ in range(int(input()))]

  while Y:
    cd=[i for i in l if (i[0] in X and i[1] in Y) or (i[0] in Y and i[1] in X)]
    cd=sorted(cd,key=lambda x:x[2])[0]
    if cd[0] in X and cd[1] in Y:
      X.add(cd[1])
      Y=Y-X
    elif cd[0] in Y and cd[1] in X:
      X.add(cd[0])
      Y=Y-X
    s+=int(cd[2]/100-1)
  print(s)
