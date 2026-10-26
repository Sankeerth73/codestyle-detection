from sys import stdin
input = int(stdin.readline().rstrip())
output = "No"
for i in range(1, 10):
    if (input % i == 0) & ((input / i) <= 9):
        output = "Yes"
        break
print(output)