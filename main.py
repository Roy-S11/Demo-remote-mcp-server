import os
from fastmcp import FastMCP
import sqlite3
import json
import bcrypt
import jwt
import datetime

# env variable
SECRET_KEY = os.getenv("SECRET_KEY", "supersecretkey")


#create a FastMCP server instance
mcp = FastMCP(name = "Daily expenses server")

# Database path (same directory as this script)
DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")

#JSON Resource path
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__),"categories.json")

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
                  user_id INTEGER NOT NULL,
                  date TEXT NOT NULL,
                  amount REAL NOT NULL,
                  category TEXT NOT NULL,
                  subcategory TEXT DEFAULT '',
                  note TEXT DEFAULT '',
                  FOREIGN KEY (user_id) REFERENCES users(id)
                  )
            """)
        
init_db()


def get_user_id(token):
    #Extract user_id from JWT token
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload["user_id"]
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


@mcp.tool
def register_user(username,password):
    """Register a new user"""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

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
        cursor = conn.cursor()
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
        


                # Categories Resource
@mcp.resource("expense://categories", mime_type="application/json")
def categories():
    """Return all categories and subcategories from a JSON file."""
    if not os.path.exists(CATEGORIES_PATH):
        return json.dumps({"error": "Categories file not found."})
    
    with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    return json.dumps(data, ensure_ascii=False, indent=2)


                        # Add tool
@mcp.tool
def add_expense(token, date, amount, category, subcategory="", note =""):

    user_id = get_user_id(token)
    if not user_id:
        return{"status":"error","message":"Authentication required"}
    
    """Insert a new expense record into the database"""
    with sqlite3.connect(DB_PATH) as conn: #database connection object
        cursor = conn.cursor() #This line creates that messenger object and stores it in the variable cursor.
        cursor.execute(
            """
            INSERT INTO expenses(user_id, date, amount, category, subcategory,note)
            VALUES (?,?,?,?,?,?)
            """,
            (user_id, date, amount, category, subcategory,note) #function arguments:
        )
        conn.commit()
        return {"status":"ok","id":cursor.lastrowid}
    

                    #list of expenses tool
@mcp.tool
def list_expenses(token, start_date,last_date):

    user_id = get_user_id(token)
    if not user_id:
        return{"status":"error","message":"Authentication required"}
    
    """Show the expenses record from the database"""
    with sqlite3.connect(DB_PATH) as conn: #database connection object
        cursor = conn.cursor() #This line creates that messenger object and stores it in the variable cursor.
        cursor.execute(
            """
            SELECT id, date, amount, category, subcategory,note
            FROM expenses
            WHERE user_id = ? AND date BETWEEN ? AND ?
            ORDER BY id
            ASC
            """,
            (user_id,start_date,last_date)
        )
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols,r)) for r in cursor.fetchall()]
    
                        # Summarize Tool
@mcp.tool
def summarize(token, start_date, last_date, category=None):
    user_id = get_user_id(token)
    if not user_id:
        return{"status":"error","message":"Authentication required"}
    
    """Summarize the expenses by category within a date range"""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        
        # Adjust query depending on whether category filter is applied
        if category is not None:
            query = """
                SELECT category, SUM(amount) AS total_amount
                FROM expenses
                WHERE user_id = ? AND date BETWEEN ? AND ? AND category = ?
                GROUP BY category
                ORDER BY category
            """
            params = [user_id, start_date, last_date, category]
        else:
            query = """
                SELECT category, SUM(amount) AS total_amount
                FROM expenses
                WHERE user_id = ? AND date BETWEEN ? AND ?
                GROUP BY category
                ORDER BY category
            """
            params = [user_id, start_date, last_date]
        
        cursor.execute(query, params)
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, r)) for r in cursor.fetchall()]

                        # Update tool
@mcp.tool
def update_expense(token, id, date=None, amount=None, category=None, subcategory=None, note=None):
    user_id = get_user_id(token)
    if not user_id:
        return{"status":"error","message":"Authentication required"}
    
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
        params.append(user_id)
        query = f"UPDATE expenses SET {', '.join(fields)} WHERE id = ? AND user_id = ?"
        cursor.execute(query, params)
        conn.commit()
        return {"status": "ok", "updated_rows": cursor.rowcount}

                    # Delete tool
@mcp.tool
def delete_expense(token, id):
    user_id = get_user_id(token)
    if not user_id:
        return{"status":"error","message":"Authentication required"}
    
    """Delete an expense record by ID."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (id,user_id))
        conn.commit()
        return {"status": "ok", "deleted_rows": cursor.rowcount}
    
    # Search tool(when your Database is huge)    
@mcp.tool
def search_expense(token, date=None, category=None, subcategory=None, note=None):
    user_id = get_user_id(token)
    if not user_id:
        return{"status":"error","message":"Authentication required"}
    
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
            WHERE user_id = ? AND {where_clause}
            ORDER BY date DESC
        """
        params.insert(0, user_id)
        cursor.execute(query, params)
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, r)) for r in cursor.fetchall()]

# start the server
if __name__ == "__main__":
    mcp.run(transport="http", host = "0.0.0.0", port = 8000)
    # mcp.run()->transport set to STDIO
