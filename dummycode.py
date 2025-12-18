import os
from fastmcp import FastMCP
import sqlite3
import bcrypt
import jwt
import datetime

# env variable
SECRET_KEY = "supersecretkey"

#create a FastMCP server instance
mcp = FastMCP(name = "Daily expenses server")

# Database path (same directory as this script)
DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")

def init_db():
    """Initialize the expenses database and create table if not exists."""
    with sqlite3.connect(DB_PATH) as c:
        # User Table
        c.execute("""
            CREATE TABLE IF NOT EXISTS users(
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL
                  )
                """)
        
        # Expenses Table
        c.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  date TEXT NOT NULL,
                  amount REAL NOT NULL,
                  category TEXT NOT NULL,
                  subcategory TEXT DEFAULT '',
                  note TEXT DEFAULT ''
                  )
            """)
        
init_db()


def get_user_id(token):
    #Extract user_id from JWT token
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithm=["HS256"])
        return payload["user_id"]
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


@mcp.tool
def register_user(username,password):
    """Register a new user"""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor

        #its convert the password into a secure hash
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())

        try:
            cursor.execute("INSERT INTO users(username,password) VALUES (?, ?)",(username, hashed))
            conn.commit()
            return {"status":"ok","message":"User registered successfully"}
        except sqlite3.IntegrityError:
            return {"status":"error","message":"Username already exist"}


@mcp.tool
def login_user(username,password):
    """Login and return JWT token"""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor
        cursor.execute("SELECT id, password FROM users WHERE username =?",(username,))
        user = cursor.fetchone()
        if not user:
            return{"status":"error","message":"User not found"}
        
        user_id, hashed = user

        if bcrypt.checkpw(password.encode(), hashed):
            token = jwt.encode(
                {"user_id":user_id,"exp":datetime.datetime.utcnow() + datetime.timedelta(hours=2)},
                SECRET_KEY,
                algorithm = "HS256"
            )
            return {"status":"ok","token":token}
        else:
            return {"status":"error","message":"Invalid password"}

@mcp.tool
def add_expense(date, amount, category, subcategory="", note =""):
    """Insert a new expense record into the database"""
    with sqlite3.connect(DB_PATH) as conn: #database connection object
        cursor = conn.cursor() #This line creates that messenger object and stores it in the variable cursor.
        cursor.execute(
            """
            INSERT INTO expenses(date, amount, category, subcategory,note)
            VALUES (?,?,?,?,?)
            """,
            (date, amount, category, subcategory,note) #function arguments:
        )
        conn.commit()
        return {"status":"ok","id":cursor.lastrowid}
    
@mcp.tool
def list_expenses(start_date,last_date):
    """Show the expenses record from the database"""
    with sqlite3.connect(DB_PATH) as conn: #database connection object
        cursor = conn.cursor() #This line creates that messenger object and stores it in the variable cursor.
        cursor.execute(
            """
            SELECT id, date, amount, category, subcategory,note
            FROM expenses
            WHERE DATE BETWEEN ? AND ?
            ORDER BY id
            ASC
            """,
            (start_date,last_date)
        )
        cols = [d[0] for d in cursor.description]
    return [dict(zip(cols,r)) for r in cursor.fetchall()]

@mcp.tool
def summarize(start_date, last_date, category=None):
    """Summarize the expenses by category within a date range"""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        
        # Adjust query depending on whether category filter is applied
        if category is not None:
            query = """
                SELECT category, SUM(amount) AS total_amount
                FROM expenses
                WHERE date BETWEEN ? AND ? AND category = ?
                GROUP BY category
                ORDER BY category
            """
            params = [start_date, last_date, category]
        else:
            query = """
                SELECT category, SUM(amount) AS total_amount
                FROM expenses
                WHERE date BETWEEN ? AND ?
                GROUP BY category
                ORDER BY category
            """
            params = [start_date, last_date]
        
        cursor.execute(query, params)
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, r)) for r in cursor.fetchall()]
@mcp.tool
def update_expense(id, date=None, amount=None, category=None, subcategory=None, note=None):
    """Update selected fields of an expense record."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        fields, params = [], []

        if date is not None:
            fields.append("date = ?")
            params.append(date)
        if amount is not None:
            fields.append("amount = ?")
            params.append(amount)
        if category is not None:
            fields.append("category = ?")
            params.append(category)
        if subcategory is not None:
            fields.append("subcategory = ?")
            params.append(subcategory)
        if note is not None:
            fields.append("note = ?")
            params.append(note)
        if not fields:
            return {"status": "error", "message": "No fields to update"}

        params.append(id)
        query = f"UPDATE expenses SET {', '.join(fields)} WHERE id = ?"
        cursor.execute(query, params)
        conn.commit()
        return {"status": "ok", "updated_rows": cursor.rowcount}

@mcp.tool
def delete_expense(id):
    """Delete an expense record by ID."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE id = ?", (id,))
        conn.commit()
        return {"status": "ok", "deleted_rows": cursor.rowcount}

@mcp.tool
def search_expense(date=None, category=None, subcategory=None, note=None):
    """Find expenses matching given criteria."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        
        conditions, params = [], []
        if date:
            conditions.append("date = ?")
            params.append(date)
        if category:
            conditions.append("category LIKE ?")
            params.append(f"%{category}%")
        if subcategory:
            conditions.append("subcategory LIKE ?")
            params.append(f"%{subcategory}%")
        if note:
            conditions.append("note LIKE ?")
            params.append(f"%{note}%")
        
        where_clause = " AND ".join(conditions) if conditions else "1"
        query = f"""
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE {where_clause}
            ORDER BY date DESC
        """
        cursor.execute(query, params)
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, r)) for r in cursor.fetchall()]
    

CATEGORIES_PATH = os.path.join(os.path.dirname(__file__),"categories.json")

import os
import json

@mcp.resource("expense://categories", mime_type="application/json")
def categories():
    """Return all categories and subcategories from a JSON file."""
    if not os.path.exists(CATEGORIES_PATH):
        return json.dumps({"error": "Categories file not found."})
    
    with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    return json.dumps(data, ensure_ascii=False, indent=2)






    
