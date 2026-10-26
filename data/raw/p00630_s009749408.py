while True:
    words, type_ = input().split()
    if type_ == "L":
        if "_" in words:
            words = words.split("_")
            words = words[0] + "".join([w[0].upper() + w[1:] for w in words[1:]])
        else:
            words = words[0].lower() + words[1:]
    elif type_ == "U":
        if "_" in words:
            words = words.split("_")
            words = "".join([w[0].upper() + w[1:] for w in words])
        else:
            words = words[0].upper() + words[1:]
    elif type_ == "D":
        indices = [i for i, w in enumerate(words) if w.isupper()] + [len(words)]
        if words[0].islower():
            indices.insert(0, 0)
        words = "_".join([words[indices[i]].lower() + words[indices[i]+1: indices[i+1]] for i in range(len(indices) - 1)])
    else:
        break
    print(words)


