n=int(input())
i=0
a=0
s=input()
while i<n-1:
	if s[i]+s[i+1]=="OX" or s[i]+s[i+1]=="XO":
		i+=2
		a+=1
	else:
		i+=1
print(a)
