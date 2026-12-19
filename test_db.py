from db import get_parts


try:
    parts = get_parts()
    print("SQLite connection successful!")
    print("Parts currently in database:", parts)
except Exception as error:
    print("Database check failed:", error)
