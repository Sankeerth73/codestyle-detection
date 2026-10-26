while True:
    try:
        li=list(input())
        JOI=0
        IOI=0
        for i in range(len(li)-2):
            if li[i]=='J' and li[i+1]=='O' and li[i+2]=='I':
                JOI+=1
            if li[i]=='I' and li[i+1]=='O' and li[i+2]=='I':
                IOI+=1
        print(JOI)
        print(IOI)
        
    except:
        break
