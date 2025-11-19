# from fastmcp import FastMCP
# import random
# import json

# mcp = FastMCP("Simple calculator server")

# @mcp.tool
# def add(a: int, b: int) -> int:
#     """Add two numbers."""
#     return a + b

# @mcp.tool
# def random_number(min_value: int = 1, max_value: int = 100) -> int:
#     """Generate a random number between min_value and max_value."""
#     return random.randint(min_value, max_value)

# @mcp.resource("info://server")
# def server_info() -> str:
#     """Return server information in JSON format."""
#     info = {
#         "name": "Simple Calculator Server",
#         "version": "1.0.0",
#         "description": "A server that provides basic calculator functions and random number generation.",
#         "tools": ["add", "random_number"]
#     }
#     return json.dumps(info, indent=2)


from fastmcp import FastMCP
import os
import sqlite3
import json
import base64
from io import BytesIO
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for server environments
import matplotlib.pyplot as plt

DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__), "categories.json")

mcp = FastMCP("Expense Tracker Server")

def init_db():
    """Initialize the database with expenses and credits tables."""
    with sqlite3.connect(DB_PATH) as c:
        # Create expenses table
        c.execute("""
                  CREATE TABLE IF NOT EXISTS expenses (
                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                      date TEXT NOT NULL,
                      amount REAL NOT NULL,
                      category TEXT NOT NULL,
                      subcategory TEXT DEFAULT '',
                      note TEXT DEFAULT ''
                    )
        """)
        
        # Create credits table for income/money received
        c.execute("""
                  CREATE TABLE IF NOT EXISTS credits (
                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                      date TEXT NOT NULL,
                      amount REAL NOT NULL,
                      source TEXT NOT NULL,
                      note TEXT DEFAULT ''
                    )
        """)

init_db()

# ============= EXPENSE TOOLS =============

@mcp.tool()
def add_expense(date, amount, category, subcategory="", note=""):
    """Add a new expense to the database."""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            "INSERT INTO expenses (date, amount, category, subcategory, note) VALUES (?, ?, ?, ?, ?)",
            (date, amount, category, subcategory, note)
        )
        return {"status": "ok", "id": cur.lastrowid}

@mcp.tool()
def list_expenses(start_date, end_date):
    """List expense entries within an inclusive date range."""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY id ASC
            """,
            (start_date, end_date)
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

@mcp.tool()
def edit_expense(expense_id, date=None, amount=None, category=None, subcategory=None, note=None):
    """
    Edit an existing expense by its ID.
    Only provided fields will be updated, others remain unchanged.
    """
    with sqlite3.connect(DB_PATH) as c:
        # First check if the expense exists
        cur = c.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,))
        if not cur.fetchone():
            return {"status": "error", "message": f"Expense ID {expense_id} not found"}
        
        # Build update query dynamically based on provided fields
        updates = []
        params = []
        
        if date is not None:
            updates.append("date = ?")
            params.append(date)
        if amount is not None:
            updates.append("amount = ?")
            params.append(amount)
        if category is not None:
            updates.append("category = ?")
            params.append(category)
        if subcategory is not None:
            updates.append("subcategory = ?")
            params.append(subcategory)
        if note is not None:
            updates.append("note = ?")
            params.append(note)
        
        if not updates:
            return {"status": "error", "message": "No fields to update"}
        
        params.append(expense_id)
        query = f"UPDATE expenses SET {', '.join(updates)} WHERE id = ?"
        c.execute(query, params)
        
        return {"status": "ok", "message": f"Expense ID {expense_id} updated successfully"}

@mcp.tool()
def delete_expenses(start_date=None, end_date=None, delete_all=False):
    """
    Delete expenses based on date range or delete all expenses.
    - If delete_all=True: Delete all expenses
    - If only start_date provided: Delete expenses on that specific date
    - If both start_date and end_date provided: Delete expenses in that range (inclusive)
    """
    with sqlite3.connect(DB_PATH) as c:
        if delete_all:
            # Delete all expenses
            cur = c.execute("DELETE FROM expenses")
            return {"status": "ok", "deleted_count": cur.rowcount, "message": "All expenses deleted"}
        
        elif start_date and not end_date:
            # Delete expenses on a specific date
            cur = c.execute("DELETE FROM expenses WHERE date = ?", (start_date,))
            return {"status": "ok", "deleted_count": cur.rowcount, "message": f"Deleted expenses on {start_date}"}
        
        elif start_date and end_date:
            # Delete expenses in date range
            cur = c.execute("DELETE FROM expenses WHERE date BETWEEN ? AND ?", (start_date, end_date))
            return {"status": "ok", "deleted_count": cur.rowcount, "message": f"Deleted expenses from {start_date} to {end_date}"}
        
        else:
            return {"status": "error", "message": "Please provide start_date or set delete_all=True"}

@mcp.tool()
def summarize(start_date, end_date, category=None):
    """Summarize expenses by category within an inclusive date range."""
    with sqlite3.connect(DB_PATH) as c:
        query = (
            """
            SELECT category, SUM(amount) AS total_amount
            FROM expenses
            WHERE date BETWEEN ? AND ?
            """
        )
        params = [start_date, end_date]

        if category:
            query += " AND category = ?"
            params.append(category)

        query += " GROUP BY category ORDER BY category ASC"

        cur = c.execute(query, params)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

# ============= CREDIT TOOLS =============

@mcp.tool()
def add_credit(date, amount, source, note=""):
    """
    Add a new credit (income/money received) to the database.
    Source examples: 'Salary', 'Gift', 'Freelance', 'Refund', etc.
    """
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            "INSERT INTO credits (date, amount, source, note) VALUES (?, ?, ?, ?)",
            (date, amount, source, note)
        )
        return {"status": "ok", "id": cur.lastrowid}

@mcp.tool()
def list_credits(start_date, end_date):
    """List credit entries within an inclusive date range."""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            """
            SELECT id, date, amount, source, note
            FROM credits
            WHERE date BETWEEN ? AND ?
            ORDER BY id ASC
            """,
            (start_date, end_date)
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

@mcp.tool()
def edit_credit(credit_id, date=None, amount=None, source=None, note=None):
    """
    Edit an existing credit by its ID.
    Only provided fields will be updated, others remain unchanged.
    """
    with sqlite3.connect(DB_PATH) as c:
        # Check if credit exists
        cur = c.execute("SELECT * FROM credits WHERE id = ?", (credit_id,))
        if not cur.fetchone():
            return {"status": "error", "message": f"Credit ID {credit_id} not found"}
        
        # Build update query
        updates = []
        params = []
        
        if date is not None:
            updates.append("date = ?")
            params.append(date)
        if amount is not None:
            updates.append("amount = ?")
            params.append(amount)
        if source is not None:
            updates.append("source = ?")
            params.append(source)
        if note is not None:
            updates.append("note = ?")
            params.append(note)
        
        if not updates:
            return {"status": "error", "message": "No fields to update"}
        
        params.append(credit_id)
        query = f"UPDATE credits SET {', '.join(updates)} WHERE id = ?"
        c.execute(query, params)
        
        return {"status": "ok", "message": f"Credit ID {credit_id} updated successfully"}

@mcp.tool()
def delete_credits(start_date=None, end_date=None, delete_all=False):
    """
    Delete credits based on date range or delete all credits.
    - If delete_all=True: Delete all credits
    - If only start_date provided: Delete credits on that specific date
    - If both start_date and end_date provided: Delete credits in that range (inclusive)
    """
    with sqlite3.connect(DB_PATH) as c:
        if delete_all:
            cur = c.execute("DELETE FROM credits")
            return {"status": "ok", "deleted_count": cur.rowcount, "message": "All credits deleted"}
        
        elif start_date and not end_date:
            cur = c.execute("DELETE FROM credits WHERE date = ?", (start_date,))
            return {"status": "ok", "deleted_count": cur.rowcount, "message": f"Deleted credits on {start_date}"}
        
        elif start_date and end_date:
            cur = c.execute("DELETE FROM credits WHERE date BETWEEN ? AND ?", (start_date, end_date))
            return {"status": "ok", "deleted_count": cur.rowcount, "message": f"Deleted credits from {start_date} to {end_date}"}
        
        else:
            return {"status": "error", "message": "Please provide start_date or set delete_all=True"}

# ============= VISUALIZATION TOOL =============

@mcp.tool()
def visualize_finances(start_date, end_date, chart_type="summary"):
    """
    Generate financial visualization charts for the given date range.
    
    Chart types:
    - 'summary': Pie chart showing Credits, Expenses, and Savings
    - 'expenses_pie': Pie chart showing breakdown of expenses by category
    - 'credits_pie': Pie chart showing breakdown of credits by source
    - 'expenses_bar': Bar chart showing expenses by category
    - 'credits_bar': Bar chart showing credits by source
    - 'comparison': Bar chart comparing total credits vs total expenses
    
    Returns: Base64 encoded PNG image and summary statistics
    """
    with sqlite3.connect(DB_PATH) as c:
        # Get total credits
        cur = c.execute(
            "SELECT SUM(amount) FROM credits WHERE date BETWEEN ? AND ?",
            (start_date, end_date)
        )
        total_credits = cur.fetchone()[0] or 0
        
        # Get total expenses
        cur = c.execute(
            "SELECT SUM(amount) FROM expenses WHERE date BETWEEN ? AND ?",
            (start_date, end_date)
        )
        total_expenses = cur.fetchone()[0] or 0
        
        # Calculate savings
        savings = total_credits - total_expenses
        
        # Get credits breakdown by source
        cur = c.execute(
            """
            SELECT source, SUM(amount) as total
            FROM credits
            WHERE date BETWEEN ? AND ?
            GROUP BY source
            ORDER BY total DESC
            """,
            (start_date, end_date)
        )
        credits_breakdown = cur.fetchall()
        
        # Get expenses breakdown by category
        cur = c.execute(
            """
            SELECT category, SUM(amount) as total
            FROM expenses
            WHERE date BETWEEN ? AND ?
            GROUP BY category
            ORDER BY total DESC
            """,
            (start_date, end_date)
        )
        expenses_breakdown = cur.fetchall()
    
    # Create the chart based on type
    fig, ax = plt.subplots(figsize=(10, 6))
    
    if chart_type == "summary":
        # Pie chart: Credits, Expenses, Savings
        if total_credits == 0 and total_expenses == 0:
            plt.text(0.5, 0.5, 'No data available', 
                    horizontalalignment='center', verticalalignment='center',
                    transform=ax.transAxes, fontsize=14)
        else:
            labels = []
            sizes = []
            colors = []
            
            if total_credits > 0:
                labels.append(f'Credits\n₹{total_credits:.2f}')
                sizes.append(total_credits)
                colors.append('#3B82F6')  # Blue
            
            if total_expenses > 0:
                labels.append(f'Expenses\n₹{total_expenses:.2f}')
                sizes.append(total_expenses)
                colors.append('#EF4444')  # Red
            
            if savings > 0:
                labels.append(f'Savings\n₹{savings:.2f}')
                sizes.append(savings)
                colors.append('#10B981')  # Green
            elif savings < 0:
                labels.append(f'Deficit\n₹{abs(savings):.2f}')
                sizes.append(abs(savings))
                colors.append('#F59E0B')  # Orange
            
            ax.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90)
            ax.set_title(f'Financial Summary\n{start_date} to {end_date}', fontsize=14, fontweight='bold')
    
    elif chart_type == "expenses_pie":
        # Pie chart: Expenses by category
        if not expenses_breakdown:
            plt.text(0.5, 0.5, 'No expenses in this period', 
                    horizontalalignment='center', verticalalignment='center',
                    transform=ax.transAxes, fontsize=14)
        else:
            categories = [row[0] for row in expenses_breakdown]
            amounts = [row[1] for row in expenses_breakdown]
            
            # Generate different shades of red for expenses
            colors = plt.cm.Reds(range(50, 250, 200 // len(categories)))
            
            ax.pie(amounts, labels=categories, colors=colors, autopct='%1.1f%%', startangle=90)
            ax.set_title(f'Expenses by Category\n{start_date} to {end_date}', fontsize=14, fontweight='bold')
    
    elif chart_type == "credits_pie":
        # Pie chart: Credits by source
        if not credits_breakdown:
            plt.text(0.5, 0.5, 'No credits in this period', 
                    horizontalalignment='center', verticalalignment='center',
                    transform=ax.transAxes, fontsize=14)
        else:
            sources = [row[0] for row in credits_breakdown]
            amounts = [row[1] for row in credits_breakdown]
            
            # Generate different shades of blue for credits
            colors = plt.cm.Blues(range(50, 250, 200 // len(sources)))
            
            ax.pie(amounts, labels=sources, colors=colors, autopct='%1.1f%%', startangle=90)
            ax.set_title(f'Credits by Source\n{start_date} to {end_date}', fontsize=14, fontweight='bold')
    
    elif chart_type == "expenses_bar":
        # Bar chart: Expenses by category
        if not expenses_breakdown:
            plt.text(0.5, 0.5, 'No expenses in this period', 
                    horizontalalignment='center', verticalalignment='center',
                    transform=ax.transAxes, fontsize=14)
        else:
            categories = [row[0] for row in expenses_breakdown]
            amounts = [row[1] for row in expenses_breakdown]
            
            # Generate different shades of red for expenses
            colors = plt.cm.Reds(range(50, 250, 200 // len(categories)))
            
            bars = ax.bar(categories, amounts, color=colors)
            ax.set_xlabel('Category', fontsize=12)
            ax.set_ylabel('Amount (₹)', fontsize=12)
            ax.set_title(f'Expenses by Category\n{start_date} to {end_date}', fontsize=14, fontweight='bold')
            plt.xticks(rotation=45, ha='right')
            
            # Add value labels on bars
            for bar in bars:
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height,
                       f'₹{height:.2f}', ha='center', va='bottom', fontsize=9)
    
    elif chart_type == "credits_bar":
        # Bar chart: Credits by source
        if not credits_breakdown:
            plt.text(0.5, 0.5, 'No credits in this period', 
                    horizontalalignment='center', verticalalignment='center',
                    transform=ax.transAxes, fontsize=14)
        else:
            sources = [row[0] for row in credits_breakdown]
            amounts = [row[1] for row in credits_breakdown]
            
            # Generate different shades of blue for credits
            colors = plt.cm.Blues(range(50, 250, 200 // len(sources)))
            
            bars = ax.bar(sources, amounts, color=colors)
            ax.set_xlabel('Source', fontsize=12)
            ax.set_ylabel('Amount (₹)', fontsize=12)
            ax.set_title(f'Credits by Source\n{start_date} to {end_date}', fontsize=14, fontweight='bold')
            plt.xticks(rotation=45, ha='right')
            
            # Add value labels on bars
            for bar in bars:
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height,
                       f'₹{height:.2f}', ha='center', va='bottom', fontsize=9)
    
    elif chart_type == "comparison":
        # Bar chart: Credits vs Expenses comparison
        categories = ['Credits', 'Expenses']
        amounts = [total_credits, total_expenses]
        colors = ['#3B82F6', '#EF4444']  # Blue for credits, Red for expenses
        
        bars = ax.bar(categories, amounts, color=colors, width=0.6)
        ax.set_ylabel('Amount (₹)', fontsize=12)
        ax.set_title(f'Credits vs Expenses\n{start_date} to {end_date}', fontsize=14, fontweight='bold')
        
        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'₹{height:.2f}', ha='center', va='bottom', fontsize=10)
        
        # Add savings line
        if savings != 0:
            ax.axhline(y=savings, color='#10B981' if savings > 0 else '#F59E0B', 
                      linestyle='--', linewidth=2, 
                      label=f'{"Savings" if savings > 0 else "Deficit"}: ₹{abs(savings):.2f}')
            ax.legend()
    
    else:
        plt.text(0.5, 0.5, f'Invalid chart type: {chart_type}', 
                horizontalalignment='center', verticalalignment='center',
                transform=ax.transAxes, fontsize=14)
    
    # Adjust layout to prevent label cutoff
    plt.tight_layout()
    
    # Convert plot to base64 encoded image
    buffer = BytesIO()
    plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
    buffer.seek(0)
    image_base64 = base64.b64encode(buffer.read()).decode('utf-8')
    plt.close()
    
    # Prepare result with summary statistics and image
    result = {
        "status": "ok",
        "chart_type": chart_type,
        "date_range": {
            "start": start_date,
            "end": end_date
        },
        "summary": {
            "total_credits": round(total_credits, 2),
            "total_expenses": round(total_expenses, 2),
            "savings": round(savings, 2),
            "savings_rate": round((savings / total_credits * 100) if total_credits > 0 else 0, 2)
        },
        "image": f"data:image/png;base64,{image_base64}",
        "message": "Chart generated successfully"
    }
    
    return result

# ============= RESOURCE =============

@mcp.resource("expense://categories", mime_type="application/json")
def categories():
    """Read categories from JSON file."""
    # Read fresh each time so you can edit the file without restarting
    with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)

####### RUN COMMAND ########
# fastmcp run main.py --transport http --host 0.0.0.0 --port 8000
# or,
# uv run main.py
# It is a remote server now. You can connect to it to claude, but not in the free version.
# To deploy it on claude you have to make a proxy server from where you would connect this remote server locally like how we have done previously.