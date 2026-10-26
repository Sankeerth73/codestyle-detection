import collections
while 1:
    n=int(input())
    if n==0:break
    words=[]
    words_match=[]
    count=0
    ans=[]
    for i in range(n):
        words+=list(map(str,input().split()))
    keyword=input()
    words.sort()
    for i in words:
        if keyword==i[0]:words_match.append(i)
    count_dict = collections.Counter(words_match)
    ans=count_dict.most_common(5)
    if ans==[]:
        print("NA")
    else:
        for i in range(len(ans)):
            if i>0:print(" ",end="")
            print(ans[i][0],end="")
        print()
