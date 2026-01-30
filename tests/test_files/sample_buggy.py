# Sample file with intentional bugs and code smells for testing CodeSentry
# This file contains various issues that the AI reviewer should detect

import os
import sys
import json  # Unused import

def calculate_average(numbers):
    # Bug: Division by zero when list is empty
    total = sum(numbers)
    return total / len(numbers)


def process_user_data(user_id):
    # Security: SQL Injection vulnerability
    query = f"SELECT * FROM users WHERE id = {user_id}"
    # Would execute query here...
    return query


def get_user_name(users, index):
    # Bug: No bounds checking
    return users[index]


class DataProcessor:
    def __init__(self):
        self.data = []
        self.processed = False
    
    def load_data(self, filepath):
        # Code smell: No error handling
        with open(filepath) as f:
            self.data = f.read()
    
    def process(self):
        # Warning: Modifying global state
        global GLOBAL_STATE
        GLOBAL_STATE = self.data
        
        # Performance: Inefficient string concatenation in loop
        result = ""
        for i in range(1000):
            result = result + str(i)
        
        self.processed = True
        return result


def complex_logic(a, b, c, d, e, f, g):
    # Code smell: Too many parameters
    # Code smell: Overly complex nested conditions
    if a > 0:
        if b > 0:
            if c > 0:
                if d > 0:
                    if e > 0:
                        return a + b + c + d + e + f + g
    return 0


def unused_variable_example():
    # Warning: Unused variable
    x = 10
    y = 20
    z = 30  # This is never used
    return x + y


# Bug: Hardcoded credentials (security issue)
API_KEY = "sk-1234567890abcdef"
DB_PASSWORD = "admin123"


def risky_eval(user_input):
    # Security: Using eval on user input
    return eval(user_input)


def inefficient_search(items, target):
    # Performance: O(n²) when O(n) is possible
    result = []
    for i in items:
        for j in items:
            if i == target and j == target:
                result.append((i, j))
    return result
