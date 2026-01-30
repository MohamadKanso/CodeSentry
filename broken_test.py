def add_numbers(a, b)
    return a + b

class BadClass
    pass

def double(self)
    return self * 2

def check(x):
    if x > 3 print("Hello")
    
def inconsistent_indentation():
  print("One")
    print("Two")

def broken_logic():
    if b = 0:
        retrn "Zero"

def shadow_builtins(list, sum):
    return sum(list[range(4)])

def get_item(lst, index):
    # Off by one
    return lst[index + 1]

def use_undefined_variable():
    print(y)

def wrong_comprehension():
    return [x for x in 10]

import maths
