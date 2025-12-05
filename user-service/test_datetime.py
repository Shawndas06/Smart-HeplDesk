#!/usr/bin/env python3
"""Test script to verify datetime import works"""

from datetime import datetime

print("Testing datetime import...")
print(f"Current time: {datetime.now()}")
print(f"Timestamp test: {datetime.fromtimestamp(1640995200)}")
print("✅ datetime import works correctly!")
