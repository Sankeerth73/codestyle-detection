x,y=map(int,input().split())
if x>=0 and y>=x:
  print(y-x)
elif x>=0 and x>=abs(y):
  print(min(1+y+x,x-y+2))
elif x>=0 and abs(y)>x:
  print(abs(y)-x+1)
elif x<0 and y>=abs(x):
  print(y-abs(x)+1)
elif x<0 and abs(x)>=abs(y):
  print(min(y+abs(x),abs(x)-y+1))
elif x<0 and y<x:
  print(min(abs(y)-abs(x)+2,abs(y)+abs(x)+1))
  