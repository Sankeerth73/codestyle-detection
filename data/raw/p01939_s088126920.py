r = 1000000007

n, m = input().split()
n = int(n)
m = int(m)

if n==1:
	output = (m+1)%r
	print(output)
else:
	l = (m+1) // (n-1) + 1
	a = (m+1) - ((m+1) // (n-1)) * (n-1)
	e = m+1

	output = ((a+e)*l) // 2

	output = 2*output - (m+1)
	output = output % r

	print(output)