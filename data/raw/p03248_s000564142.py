a=input()
b=a[:-1]
if a[0]=='0' or a[-1]=='1' or b!=b[::-1]:
  print(-1)
  exit()
p=1
for i in range(2,len(a)+1):
  print(p,i)
  if a[i-2]=='1':
    p=i