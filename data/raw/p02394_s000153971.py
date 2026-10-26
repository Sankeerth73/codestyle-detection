s = input().rstrip().split(' ')
width = int(s[0])
height = int(s[1])
x = int(s[2])
y = int(s[3])
r = int(s[4])
if x - r >= 0 and x + r <= width and y - r >= 0 and y + r <= height:
 print("Yes")
else:
 print("No")
