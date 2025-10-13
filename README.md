🧾 Budget & Expense Tracker — FastMCP Server
  A lightweight FastMCP-based remote expense tracking server that lets users securely record, summarise, and manage expenses — all with authentication and user-specific data isolation.

🚀 Features

  💰 Add, update, delete expenses
  📊 Summarise expenses by category and date range
  🔐 User authentication using JWT
  🔑 Secure password hashing with bcrypt
  🧍‍♂️ User-specific data — each user only sees their own expenses
  🗂️ Category & subcategory management via JSON resource

⚙️ Tech Stack

  Python 3.12+
  FastMCP (Modular Component Protocol)
  SQLite3 — lightweight local database
  bcrypt for password hashing
  python-dotenv for environment variable management
  JWT (PyJWT) for secure user sessions

Environment Variables (.env)

  SECRET_KEY=your_random_secret_key_here
