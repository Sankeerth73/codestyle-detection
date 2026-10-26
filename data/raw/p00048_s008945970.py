from decimal import Decimal
import sys

def classify(w):
    if w <= Decimal("48.00"):
        return "light fly"
    elif Decimal("48.00") < w <= Decimal("51.00"):
        return "fly"
    elif Decimal("51.00") < w <= Decimal("54.00"):
        return "bantam"
    elif Decimal("54.00") < w <= Decimal("57.00"):
        return "feather"
    elif Decimal("57.00") < w <= Decimal("60.00"):
        return "light"
    elif Decimal("60.00") < w <= Decimal("64.00"):
        return "light welter"
    elif Decimal("64.00") < w <= Decimal("69.00"):
        return "welter"
    elif Decimal("69.00") < w <= Decimal("75.00"):
        return "light middle"
    elif Decimal("75.00") < w <= Decimal("81.00"):
        return "middle"
    elif Decimal("81.00") < w <= Decimal("91.00"):
        return "light heavy"
    else:
        return "heavy"
    
[print(classify(Decimal(j))) for j in [i for i in sys.stdin]]

