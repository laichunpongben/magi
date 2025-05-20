# text_helper.py

import difflib

# Function to calculate similarity between two strings
def similar(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
