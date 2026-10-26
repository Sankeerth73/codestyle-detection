import sys
for l in sys.stdin:
  t=l.split()
  l=[]
  for i in t:
    try:
      j=int(i)
      l.append(j)
    except:
      b=l.pop()
      a=l.pop()
      l.append(eval("a"+i+"b"))
  print("{:.6f}".format(l[0]))
