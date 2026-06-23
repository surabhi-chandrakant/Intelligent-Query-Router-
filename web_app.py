"""
Interactive Intelligent Query Router - Web Application
Single file deployment with FastAPI backend and modern UI
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import time
import sqlite3
import json
import os
import re
from datetime import datetime, timedelta
from loguru import logger
import uvicorn


# ============================================================================
# MODELS
# ============================================================================

class QueryRequest(BaseModel):
    query: str
    context: Optional[Dict[str, Any]] = None
    max_results: int = 10


class SQLResult(BaseModel):
    query_type: str = "sql"
    sql_query: str
    results: List[Dict[str, Any]]
    row_count: int
    execution_time_ms: float


class TextResult(BaseModel):
    query_type: str = "text"
    documents: List[Dict[str, Any]]
    similarity_scores: List[float]
    search_time_ms: float


class RouterResponse(BaseModel):
    query_type: str
    sql_result: Optional[SQLResult] = None
    text_result: Optional[TextResult] = None
    confidence_score: float
    processing_time_ms: float


# ============================================================================
# DATABASE SETUP
# ============================================================================

class SimpleDatabase:
    """Simple SQLite database with sample data"""
    
    def __init__(self):
        self.db_path = "demo_database.db"
        self.init_database()
    
    def init_database(self):
        """Initialize database with sample tables and data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER DEFAULT 0
            );
            
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                email TEXT UNIQUE,
                city TEXT,
                join_date DATE DEFAULT CURRENT_DATE
            );
            
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                customer_id INTEGER,
                amount REAL NOT NULL,
                quantity INTEGER DEFAULT 1,
                sale_date DATE DEFAULT CURRENT_DATE,
                FOREIGN KEY (product_id) REFERENCES products(id),
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            );
            
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                salary REAL NOT NULL,
                hire_date DATE DEFAULT CURRENT_DATE
            );
        """)
        
        # Check if data already exists
        cursor.execute("SELECT COUNT(*) FROM products")
        if cursor.fetchone()[0] == 0:
            self._insert_sample_data(cursor)
        
        conn.commit()
        conn.close()
        logger.info("Database initialized with sample data")
    
    def _insert_sample_data(self, cursor):
        """Insert comprehensive sample data"""
        
        # Products
        products = [
            ("MacBook Pro 16\"", "Electronics", 2499.99, 50),
            ("iPhone 15 Pro", "Electronics", 999.99, 100),
            ("Samsung Galaxy S24", "Electronics", 899.99, 75),
            ("Sony WH-1000XM5", "Electronics", 349.99, 200),
            ("Dell 27\" Monitor", "Electronics", 449.99, 60),
            ("iPad Air", "Electronics", 599.99, 80),
            ("Logitech MX Master 3S", "Accessories", 99.99, 150),
            ("USB-C Hub", "Accessories", 49.99, 300),
            ("Wireless Keyboard", "Accessories", 79.99, 120),
            ("Laptop Stand", "Accessories", 39.99, 200),
            ("Office Chair", "Furniture", 299.99, 40),
            ("Standing Desk", "Furniture", 599.99, 30),
            ("Desk Lamp", "Furniture", 45.99, 100),
            ("Ergonomic Mouse Pad", "Accessories", 29.99, 250),
        ]
        cursor.executemany(
            "INSERT INTO products (product_name, category, price, stock) VALUES (?, ?, ?, ?)",
            products
        )
        
        # Customers
        customers = [
            ("Alice Johnson", "alice@email.com", "New York", "2024-01-15"),
            ("Bob Smith", "bob@email.com", "Los Angeles", "2024-01-20"),
            ("Carol Williams", "carol@email.com", "Chicago", "2024-02-01"),
            ("David Brown", "david@email.com", "Houston", "2024-02-15"),
            ("Emma Davis", "emma@email.com", "Phoenix", "2024-03-01"),
            ("Frank Miller", "frank@email.com", "Philadelphia", "2024-03-10"),
            ("Grace Wilson", "grace@email.com", "San Antonio", "2024-03-15"),
            ("Henry Taylor", "henry@email.com", "San Diego", "2024-04-01"),
            ("Ivy Anderson", "ivy@email.com", "Dallas", "2024-04-10"),
            ("Jack Thomas", "jack@email.com", "San Jose", "2024-05-01"),
        ]
        cursor.executemany(
            "INSERT INTO customers (customer_name, email, city, join_date) VALUES (?, ?, ?, ?)",
            customers
        )
        
        # Sales (last 6 months)
        base_date = datetime.now()
        for i in range(200):
            days_ago = (i * 1.3) % 180
            sale_date = (base_date - timedelta(days=days_ago)).strftime("%Y-%m-%d")
            product_id = (i % 14) + 1
            customer_id = (i % 10) + 1
            amount = [99.99, 2499.99, 999.99, 349.99, 449.99, 599.99, 49.99, 79.99, 39.99, 299.99, 599.99, 45.99, 29.99, 899.99][i % 14]
            quantity = (i % 3) + 1
            
            cursor.execute(
                "INSERT INTO sales (product_id, customer_id, amount, quantity, sale_date) VALUES (?, ?, ?, ?, ?)",
                (product_id, customer_id, amount * quantity, quantity, sale_date)
            )
        
        # Employees
        employees = [
            ("John Manager", "Management", 120000, "2023-01-15"),
            ("Sarah Developer", "Engineering", 95000, "2023-03-01"),
            ("Mike Designer", "Design", 85000, "2023-04-15"),
            ("Lisa Analyst", "Data", 90000, "2023-06-01"),
            ("Tom Support", "Customer Service", 55000, "2023-07-15"),
            ("Rachel Engineer", "Engineering", 100000, "2023-09-01"),
            ("Chris Marketing", "Marketing", 75000, "2023-10-15"),
            ("Patricia Sales", "Sales", 80000, "2024-01-01"),
            ("Kevin Ops", "Operations", 70000, "2024-02-01"),
            ("Amanda HR", "Human Resources", 65000, "2024-03-01"),
        ]
        cursor.executemany(
            "INSERT INTO employees (name, department, salary, hire_date) VALUES (?, ?, ?, ?)",
            employees
        )
    
    def execute_query(self, sql_query: str) -> dict:
        """Execute SQL query and return results"""
        start_time = time.time()
        
        try:
            # Safety: only allow SELECT queries
            sql_upper = sql_query.strip().upper()
            if not (sql_upper.startswith('SELECT') or sql_upper.startswith('WITH')):
                return {
                    "columns": [],
                    "rows": [],
                    "row_count": 0,
                    "execution_time_ms": 0,
                    "success": False,
                    "error": "Only SELECT queries are allowed"
                }
            
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(sql_query)
            
            if cursor.description:
                columns = [col[0] for col in cursor.description]
                rows = [dict(row) for row in cursor.fetchall()]
            else:
                columns = []
                rows = []
            
            conn.close()
            
            execution_time = (time.time() - start_time) * 1000
            
            return {
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "execution_time_ms": execution_time,
                "success": True
            }
            
        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            return {
                "columns": [],
                "rows": [],
                "row_count": 0,
                "execution_time_ms": execution_time,
                "success": False,
                "error": str(e)
            }


# ============================================================================
# SIMPLE VECTOR STORE
# ============================================================================

class SimpleVectorStore:
    """Simple vector store using keyword matching for demo purposes"""
    
    def __init__(self):
        self.documents = []
        self._load_documents()
    
    def _load_documents(self):
        """Load knowledge base documents"""
        self.documents = [
            {
                "title": "What is Machine Learning?",
                "content": "Machine learning is a subset of artificial intelligence that enables systems to learn and improve from experience without being explicitly programmed. It focuses on developing computer programs that can access data and use it to learn for themselves.",
                "category": "AI & ML",
                "tags": ["AI", "machine learning", "deep learning", "neural networks"]
            },
            {
                "title": "Introduction to SQL",
                "content": "SQL (Structured Query Language) is a standard language for storing, manipulating and retrieving data in databases. It is used to communicate with a database and perform various operations such as creating tables, inserting data, querying data, and managing database structures.",
                "category": "Databases",
                "tags": ["SQL", "database", "query", "tables"]
            },
            {
                "title": "Python Programming Basics",
                "content": "Python is a high-level, interpreted programming language known for its simplicity and readability. It supports multiple programming paradigms including procedural, object-oriented, and functional programming. Python is widely used in web development, data science, AI, and automation.",
                "category": "Programming",
                "tags": ["Python", "programming", "coding", "development"]
            },
            {
                "title": "Web Development with FastAPI",
                "content": "FastAPI is a modern, fast web framework for building APIs with Python 3.7+ based on standard Python type hints. It is designed to be easy to use while providing high performance, automatic interactive documentation, and built-in data validation.",
                "category": "Web Development",
                "tags": ["FastAPI", "API", "web", "Python", "REST"]
            },
            {
                "title": "Cloud Computing Overview",
                "content": "Cloud computing is the on-demand availability of computer system resources, especially data storage and computing power, without direct active management by the user. It allows organizations to scale their IT infrastructure without investing in physical hardware.",
                "category": "Cloud",
                "tags": ["cloud", "AWS", "Azure", "GCP", "infrastructure"]
            },
            {
                "title": "Data Analysis Techniques",
                "content": "Data analysis is the process of inspecting, cleansing, transforming, and modeling data to discover useful information, draw conclusions, and support decision-making. Common techniques include statistical analysis, data mining, and predictive modeling.",
                "category": "Data Science",
                "tags": ["data", "analysis", "statistics", "visualization"]
            },
            {
                "title": "Cybersecurity Best Practices",
                "content": "Cybersecurity involves protecting computer systems, networks, and data from digital attacks. Best practices include using strong passwords, enabling multi-factor authentication, keeping software updated, using firewalls, and training employees on security awareness.",
                "category": "Security",
                "tags": ["security", "cybersecurity", "encryption", "authentication"]
            },
            {
                "title": "Docker Containerization",
                "content": "Docker is a platform for developing, shipping, and running applications using containerization. Containers are lightweight, portable, and ensure consistency across different environments, making it easier to deploy and scale applications.",
                "category": "DevOps",
                "tags": ["Docker", "container", "DevOps", "deployment"]
            },
            {
                "title": "Git Version Control",
                "content": "Git is a distributed version control system that tracks changes in source code during software development. It enables multiple developers to work together on non-linear development, maintain history, and manage different versions of code efficiently.",
                "category": "Development",
                "tags": ["Git", "version control", "GitHub", "collaboration"]
            },
            {
                "title": "RESTful API Design",
                "content": "REST (Representational State Transfer) is an architectural style for designing networked applications. RESTful APIs use HTTP requests to perform CRUD operations on resources, following principles like statelessness, client-server separation, and uniform interface.",
                "category": "Web Development",
                "tags": ["REST", "API", "HTTP", "web services"]
            },
            {
                "title": "Database Optimization Tips",
                "content": "Database optimization improves the performance of database systems through techniques like proper indexing, query optimization, normalization, caching, partitioning, and regular maintenance. These practices help reduce response time and resource usage.",
                "category": "Databases",
                "tags": ["database", "optimization", "performance", "indexing"]
            },
            {
                "title": "Agile Development Methodology",
                "content": "Agile is an iterative approach to project management and software development that helps teams deliver value to customers faster. It emphasizes flexibility, collaboration, customer feedback, and small rapid releases rather than one large launch.",
                "category": "Development",
                "tags": ["Agile", "Scrum", "project management", "development"]
            },
        ]
    
    def search(self, query: str, top_k: int = 5) -> dict:
        """Search documents using keyword matching"""
        start_time = time.time()
        
        try:
            query_lower = query.lower()
            query_words = set(query_lower.split())
            
            # Score each document
            scored_docs = []
            for doc in self.documents:
                score = 0
                
                # Title matching
                title_lower = doc["title"].lower()
                if query_lower in title_lower:
                    score += 5
                for word in query_words:
                    if word in title_lower:
                        score += 2
                
                # Content matching
                content_lower = doc["content"].lower()
                if query_lower in content_lower:
                    score += 3
                for word in query_words:
                    if word in content_lower:
                        score += 1
                
                # Tag matching
                for tag in doc["tags"]:
                    tag_lower = tag.lower()
                    if query_lower in tag_lower:
                        score += 4
                    for word in query_words:
                        if word in tag_lower:
                            score += 2
                
                # Category matching
                if doc["category"].lower() in query_lower:
                    score += 2
                
                if score > 0:
                    scored_docs.append((score, doc))
            
            # Sort by score and get top k
            scored_docs.sort(key=lambda x: x[0], reverse=True)
            top_docs = scored_docs[:top_k]
            
            search_time = (time.time() - start_time) * 1000
            
            documents = []
            similarity_scores = []
            max_score = top_docs[0][0] if top_docs else 1
            
            for score, doc in top_docs:
                documents.append({
                    "title": doc["title"],
                    "content": doc["content"],
                    "category": doc["category"],
                    "tags": doc["tags"]
                })
                similarity_scores.append(min(score / max_score, 1.0))
            
            return {
                "documents": documents,
                "similarity_scores": similarity_scores,
                "search_time_ms": search_time,
                "success": True,
                "total_documents": len(documents)
            }
            
        except Exception as e:
            return {
                "documents": [],
                "similarity_scores": [],
                "search_time_ms": 0,
                "success": False,
                "error": str(e)
            }


# ============================================================================
# QUERY CLASSIFIER
# ============================================================================

class QueryClassifier:
    """Classify queries as SQL or Text"""
    
    def __init__(self):
        self.sql_keywords = {
            'select', 'from', 'where', 'join', 'group by', 'order by',
            'count', 'sum', 'avg', 'max', 'min', 'distinct', 'limit',
            'having', 'insert', 'update', 'delete', 'create', 'table'
        }
        
        self.analytical_terms = {
            'revenue', 'sales', 'profit', 'customer', 'order', 'transaction',
            'quarter', 'month', 'year', 'total', 'average', 'percentage',
            'growth', 'metric', 'kpi', 'report', 'analytics', 'statistics',
            'top', 'bottom', 'rank', 'comparison', 'trend', 'forecast',
            'how many', 'how much', 'list all', 'show me'
        }
        
        self.text_terms = {
            'what is', 'explain', 'describe', 'define', 'meaning',
            'how to', 'tutorial', 'guide', 'documentation', 'overview',
            'introduction', 'concept', 'difference between', 'compare'
        }
    
    def classify(self, query: str) -> tuple:
        """Classify query and return (type, confidence)"""
        query_lower = query.lower()
        query_upper = query.upper()
        
        # Check for explicit SQL
        if any(keyword in query_upper for keyword in ['SELECT', 'FROM', 'WHERE']):
            return 'sql', 0.95
        
        # Check for analytical terms
        sql_score = 0
        for term in self.analytical_terms:
            if term in query_lower:
                sql_score += 0.2
        
        # Check for text terms
        text_score = 0
        for term in self.text_terms:
            if term in query_lower:
                text_score += 0.25
        
        # Check for question words suggesting text search
        if query_lower.startswith(('what is', 'explain', 'how to', 'define')):
            text_score += 0.3
        
        # Check for data-related words
        data_terms = {'data', 'numbers', 'count', 'list', 'records'}
        if any(term in query_lower.split() for term in data_terms):
            sql_score += 0.15
        
        if sql_score > text_score:
            confidence = sql_score / (sql_score + text_score) if (sql_score + text_score) > 0 else 0.5
            return 'sql', min(confidence, 1.0)
        else:
            confidence = text_score / (sql_score + text_score) if (sql_score + text_score) > 0 else 0.5
            return 'text', min(confidence, 1.0)
    
    def generate_sql(self, query: str) -> str:
        """Generate SQL from natural language query"""
        query_lower = query.lower()
        
        # Show all tables
        if 'all tables' in query_lower or 'show tables' in query_lower or 'list tables' in query_lower:
            return "SELECT name as table_name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        
        # Products
        if 'all products' in query_lower or 'list products' in query_lower or 'show products' in query_lower:
            return "SELECT product_name, category, price, stock FROM products ORDER BY category, product_name;"
        
        # Top products
        if 'top product' in query_lower or 'best selling' in query_lower or 'most popular' in query_lower:
            return """SELECT p.product_name, COUNT(s.id) as times_sold, SUM(s.amount) as total_revenue 
                     FROM sales s 
                     JOIN products p ON s.product_id = p.id 
                     GROUP BY p.product_name 
                     ORDER BY total_revenue DESC LIMIT 10;"""
        
        # Total sales
        if 'total sales' in query_lower or 'total revenue' in query_lower or 'overall sales' in query_lower:
            if 'this month' in query_lower:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales WHERE strftime('%Y-%m', sale_date) = strftime('%Y-%m', 'now');"
            elif 'last month' in query_lower:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales WHERE strftime('%Y-%m', sale_date) = strftime('%Y-%m', 'now', '-1 month');"
            elif 'this year' in query_lower:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales WHERE strftime('%Y', sale_date) = strftime('%Y', 'now');"
            else:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales;"
        
        # Customer count
        if 'customer count' in query_lower or 'how many customers' in query_lower or 'number of customers' in query_lower:
            return "SELECT COUNT(id) as total_customers FROM customers;"
        
        # Customers by city
        if 'customer by city' in query_lower or 'customers in' in query_lower:
            return "SELECT city, COUNT(id) as customer_count FROM customers GROUP BY city ORDER BY customer_count DESC;"
        
        # Sales by category
        if 'sales by category' in query_lower or 'category sales' in query_lower:
            return """SELECT p.category, COUNT(s.id) as orders, SUM(s.amount) as revenue 
                     FROM sales s 
                     JOIN products p ON s.product_id = p.id 
                     GROUP BY p.category 
                     ORDER BY revenue DESC;"""
        
        # Recent sales
        if 'recent sales' in query_lower or 'latest sales' in query_lower or 'last sales' in query_lower:
            return """SELECT s.id, p.product_name, c.customer_name, s.amount, s.quantity, s.sale_date 
                     FROM sales s 
                     JOIN products p ON s.product_id = p.id 
                     JOIN customers c ON s.customer_id = c.id 
                     ORDER BY s.sale_date DESC LIMIT 20;"""
        
        # Employees
        if 'employee' in query_lower:
            if 'department' in query_lower:
                return "SELECT department, COUNT(id) as employee_count, AVG(salary) as avg_salary FROM employees GROUP BY department ORDER BY avg_salary DESC;"
            elif 'salary' in query_lower or 'highest paid' in query_lower:
                return "SELECT name, department, salary FROM employees ORDER BY salary DESC;"
            else:
                return "SELECT name, department, salary, hire_date FROM employees ORDER BY department, name;"
        
        # Customers
        if 'customer' in query_lower:
            return "SELECT customer_name, email, city, join_date FROM customers ORDER BY customer_name;"
        
        # Monthly sales trend
        if 'monthly' in query_lower or 'trend' in query_lower or 'by month' in query_lower:
            return """SELECT strftime('%Y-%m', sale_date) as month, 
                     COUNT(id) as orders, 
                     SUM(amount) as revenue 
                     FROM sales 
                     GROUP BY month 
                     ORDER BY month;"""
        
        # Default schema info
        return """SELECT 'Available tables: products, customers, sales, employees' as info
                 UNION ALL
                 SELECT 'Try: total sales, top products, customer count, recent sales, employees by department, monthly sales trend' as info
                 UNION ALL
                 SELECT 'Or ask: all products, customer count, sales by category' as info;"""


# ============================================================================
# INITIALIZE COMPONENTS
# ============================================================================

db = SimpleDatabase()
vector_store = SimpleVectorStore()
classifier = QueryClassifier()


# ============================================================================
# FASTAPI APP
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Intelligent Query Router...")
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="Intelligent Query Router",
    description="Smart routing between SQL and Text queries",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# HTML TEMPLATE
# ============================================================================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Intelligent Query Router</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        :root {
            --primary: #6366f1;
            --primary-dark: #4f46e5;
            --secondary: #10b981;
            --danger: #ef4444;
            --warning: #f59e0b;
            --bg: #0f172a;
            --bg-card: #1e293b;
            --bg-input: #334155;
            --text: #e2e8f0;
            --text-muted: #94a3b8;
            --border: #475569;
            --shadow: 0 4px 6px -1px rgba(0,0,0,0.3);
            --radius: 12px;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg);
            color: var(--text);
            min-height: 100vh;
            line-height: 1.6;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }

        header {
            text-align: center;
            padding: 40px 20px;
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border-bottom: 1px solid var(--border);
            margin-bottom: 30px;
        }

        header h1 {
            font-size: 2.5em;
            background: linear-gradient(135deg, #6366f1, #10b981);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 10px;
        }

        header p {
            color: var(--text-muted);
            font-size: 1.1em;
        }

        .stats-bar {
            display: flex;
            gap: 20px;
            justify-content: center;
            margin: 20px 0;
            flex-wrap: wrap;
        }

        .stat-card {
            background: var(--bg-card);
            padding: 15px 25px;
            border-radius: var(--radius);
            border: 1px solid var(--border);
            text-align: center;
            min-width: 150px;
        }

        .stat-card .number {
            font-size: 1.8em;
            font-weight: bold;
            color: var(--primary);
        }

        .stat-card .label {
            color: var(--text-muted);
            font-size: 0.9em;
        }

        .main-card {
            background: var(--bg-card);
            border-radius: var(--radius);
            padding: 30px;
            margin-bottom: 30px;
            border: 1px solid var(--border);
            box-shadow: var(--shadow);
        }

        .query-input-area {
            display: flex;
            gap: 15px;
            margin-bottom: 20px;
        }

        #queryInput {
            flex: 1;
            padding: 15px 20px;
            background: var(--bg-input);
            border: 2px solid var(--border);
            border-radius: var(--radius);
            color: var(--text);
            font-size: 1em;
            transition: all 0.3s;
        }

        #queryInput:focus {
            outline: none;
            border-color: var(--primary);
            box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.2);
        }

        #queryInput::placeholder {
            color: var(--text-muted);
        }

        .btn {
            padding: 15px 30px;
            border: none;
            border-radius: var(--radius);
            font-size: 1em;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }

        .btn-primary {
            background: var(--primary);
            color: white;
        }

        .btn-primary:hover {
            background: var(--primary-dark);
            transform: translateY(-2px);
            box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);
        }

        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            transform: none;
        }

        .example-queries {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
            margin-top: 15px;
        }

        .example-chip {
            padding: 8px 16px;
            background: var(--bg-input);
            border: 1px solid var(--border);
            border-radius: 20px;
            cursor: pointer;
            font-size: 0.9em;
            transition: all 0.3s;
            color: var(--text-muted);
        }

        .example-chip:hover {
            background: var(--primary);
            color: white;
            border-color: var(--primary);
        }

        .result-area {
            margin-top: 30px;
        }

        .result-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
            flex-wrap: wrap;
            gap: 10px;
        }

        .badge {
            padding: 6px 14px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: 600;
        }

        .badge-sql {
            background: rgba(99, 102, 241, 0.2);
            color: #818cf8;
        }

        .badge-text {
            background: rgba(16, 185, 129, 0.2);
            color: #34d399;
        }

        .confidence-bar {
            height: 6px;
            background: var(--bg-input);
            border-radius: 3px;
            overflow: hidden;
            margin: 10px 0;
        }

        .confidence-fill {
            height: 100%;
            background: linear-gradient(90deg, var(--primary), var(--secondary));
            border-radius: 3px;
            transition: width 0.5s ease;
        }

        .sql-display {
            background: #1a1a2e;
            padding: 15px 20px;
            border-radius: 8px;
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
            color: #a5d6ff;
            margin-bottom: 20px;
            border-left: 3px solid var(--primary);
            overflow-x: auto;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
            font-size: 0.9em;
        }

        th {
            background: var(--primary);
            color: white;
            padding: 12px 15px;
            text-align: left;
            font-weight: 600;
        }

        td {
            padding: 10px 15px;
            border-bottom: 1px solid var(--border);
        }

        tr:hover {
            background: rgba(99, 102, 241, 0.1);
        }

        .document-card {
            background: var(--bg-input);
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 15px;
            border-left: 3px solid var(--secondary);
            transition: all 0.3s;
        }

        .document-card:hover {
            transform: translateX(5px);
            box-shadow: var(--shadow);
        }

        .document-card h4 {
            color: var(--secondary);
            margin-bottom: 8px;
        }

        .document-card .meta {
            font-size: 0.85em;
            color: var(--text-muted);
            margin-top: 10px;
        }

        .similarity-score {
            display: inline-block;
            padding: 3px 10px;
            background: rgba(16, 185, 129, 0.2);
            border-radius: 12px;
            font-size: 0.8em;
            color: #34d399;
        }

        .loading {
            text-align: center;
            padding: 40px;
        }

        .spinner {
            width: 50px;
            height: 50px;
            border: 4px solid var(--border);
            border-top: 4px solid var(--primary);
            border-radius: 50%;
            animation: spin 1s linear infinite;
            margin: 0 auto 20px;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        .error-message {
            background: rgba(239, 68, 68, 0.1);
            border: 1px solid var(--danger);
            color: #fca5a5;
            padding: 15px 20px;
            border-radius: 8px;
            margin-top: 15px;
        }

        .empty-state {
            text-align: center;
            padding: 60px 20px;
            color: var(--text-muted);
        }

        .empty-state svg {
            width: 100px;
            height: 100px;
            opacity: 0.5;
            margin-bottom: 20px;
        }

        .toast {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 15px 25px;
            background: var(--secondary);
            color: white;
            border-radius: 8px;
            font-weight: 600;
            z-index: 1000;
            animation: slideIn 0.3s ease;
            box-shadow: var(--shadow);
        }

        @keyframes slideIn {
            from { transform: translateX(100%); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }

        @media (max-width: 768px) {
            .query-input-area {
                flex-direction: column;
            }
            
            .btn {
                width: 100%;
                justify-content: center;
            }
            
            header h1 {
                font-size: 1.8em;
            }
            
            .main-card {
                padding: 20px;
            }
            
            table {
                font-size: 0.8em;
            }
        }
    </style>
</head>
<body>
    <header>
        <h1>🧠 Intelligent Query Router</h1>
        <p>Automatically routes your questions to SQL Database or Knowledge Base</p>
    </header>

    <div class="container">
        <div class="stats-bar" id="statsBar">
            <div class="stat-card">
                <div class="number" id="totalQueries">0</div>
                <div class="label">Queries Processed</div>
            </div>
            <div class="stat-card">
                <div class="number" id="sqlCount">0</div>
                <div class="label">SQL Queries</div>
            </div>
            <div class="stat-card">
                <div class="number" id="textCount">0</div>
                <div class="label">Text Queries</div>
            </div>
            <div class="stat-card">
                <div class="number" id="avgTime">0ms</div>
                <div class="label">Avg Response Time</div>
            </div>
        </div>

        <div class="main-card">
            <div class="query-input-area">
                <input 
                    type="text" 
                    id="queryInput" 
                    placeholder="Ask anything... e.g., 'What were the total sales this year?' or 'Explain machine learning'"
                    autocomplete="off"
                >
                <button class="btn btn-primary" id="submitBtn" onclick="submitQuery()">
                    <span>🚀</span> Execute
                </button>
            </div>

            <div class="example-queries">
                <span style="color: var(--text-muted); padding: 8px 0;">Try:</span>
                <span class="example-chip" onclick="setExample('What were the total sales this month?')">💾 Total Sales</span>
                <span class="example-chip" onclick="setExample('Show me the top selling products')">📊 Top Products</span>
                <span class="example-chip" onclick="setExample('How many customers do we have?')">👥 Customer Count</span>
                <span class="example-chip" onclick="setExample('What is machine learning?')">🤖 Machine Learning</span>
                <span class="example-chip" onclick="setExample('Explain Docker containerization')">🐳 Docker</span>
                <span class="example-chip" onclick="setExample('Show monthly sales trend')">📈 Sales Trend</span>
                <span class="example-chip" onclick="setExample('List all products')">🛍️ All Products</span>
                <span class="example-chip" onclick="setExample('What is RESTful API design?')">🔗 REST API</span>
            </div>

            <div id="resultArea" class="result-area">
                <div class="empty-state">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456zM16.894 20.567L16.5 21.75l-.394-1.183a2.25 2.25 0 00-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 001.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 001.423 1.423l1.183.394-1.183.394a2.25 2.25 0 00-1.423 1.423z" />
                    </svg>
                    <h3>Ask a question to get started</h3>
                    <p style="margin-top: 10px;">The system will automatically decide whether to query the database or search the knowledge base</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        let stats = {
            totalQueries: 0,
            sqlCount: 0,
            textCount: 0,
            totalTime: 0
        };

        function updateStats() {
            document.getElementById('totalQueries').textContent = stats.totalQueries;
            document.getElementById('sqlCount').textContent = stats.sqlCount;
            document.getElementById('textCount').textContent = stats.textCount;
            const avgTime = stats.totalQueries > 0 ? Math.round(stats.totalTime / stats.totalQueries) : 0;
            document.getElementById('avgTime').textContent = avgTime + 'ms';
        }

        function setExample(query) {
            document.getElementById('queryInput').value = query;
            document.getElementById('queryInput').focus();
        }

        async function submitQuery() {
            const queryInput = document.getElementById('queryInput');
            const query = queryInput.value.trim();
            
            if (!query) {
                showToast('Please enter a query', 'warning');
                return;
            }

            const resultArea = document.getElementById('resultArea');
            const submitBtn = document.getElementById('submitBtn');
            
            // Show loading
            resultArea.innerHTML = `
                <div class="loading">
                    <div class="spinner"></div>
                    <p>Processing your query...</p>
                </div>
            `;
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<span>⏳</span> Processing...';

            try {
                const response = await fetch('/query', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ query: query })
                });

                const data = await response.json();
                
                // Update stats
                stats.totalQueries++;
                if (data.query_type === 'sql') stats.sqlCount++;
                else stats.textCount++;
                stats.totalTime += data.processing_time_ms;
                updateStats();

                // Render result
                renderResult(data, query);
                
            } catch (error) {
                resultArea.innerHTML = `
                    <div class="error-message">
                        <strong>Error:</strong> ${error.message}
                    </div>
                `;
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<span>🚀</span> Execute';
            }
        }

        function renderResult(data, query) {
            const resultArea = document.getElementById('resultArea');
            let html = '';

            // Result header
            const badgeClass = data.query_type === 'sql' ? 'badge-sql' : 'badge-text';
            const badgeText = data.query_type === 'sql' ? '💾 SQL Query' : '📚 Text Search';
            
            html += `
                <div class="result-header">
                    <div style="display: flex; gap: 10px; align-items: center;">
                        <span class="badge ${badgeClass}">${badgeText}</span>
                        <span style="color: var(--text-muted); font-size: 0.9em;">
                            Confidence: ${(data.confidence_score * 100).toFixed(1)}%
                        </span>
                    </div>
                    <span style="color: var(--text-muted); font-size: 0.85em;">
                        ⚡ ${data.processing_time_ms.toFixed(1)}ms
                    </span>
                </div>
                <div class="confidence-bar">
                    <div class="confidence-fill" style="width: ${data.confidence_score * 100}%"></div>
                </div>
            `;

            // SQL Result
            if (data.sql_result) {
                html += `
                    <div class="sql-display">
                        <strong>🔍 Generated SQL:</strong><br>
                        <code>${escapeHtml(data.sql_result.sql_query)}</code>
                    </div>
                `;

                if (data.sql_result.results && data.sql_result.results.length > 0) {
                    html += `<p style="color: var(--text-muted); margin-bottom: 10px;">Found ${data.sql_result.row_count} result(s)</p>`;
                    html += '<div style="overflow-x: auto;"><table><thead><tr>';
                    
                    // Table headers
                    const columns = Object.keys(data.sql_result.results[0]);
                    columns.forEach(col => {
                        html += `<th>${escapeHtml(col)}</th>`;
                    });
                    html += '</tr></thead><tbody>';
                    
                    // Table rows
                    data.sql_result.results.forEach(row => {
                        html += '<tr>';
                        columns.forEach(col => {
                            html += `<td>${escapeHtml(String(row[col] ?? ''))}</td>`;
                        });
                        html += '</tr>';
                    });
                    
                    html += '</tbody></table></div>';
                } else {
                    html += '<p style="color: var(--text-muted);">No results found</p>';
                }
            }

            // Text Result
            if (data.text_result && data.text_result.documents) {
                html += `<p style="color: var(--text-muted); margin-bottom: 15px;">Found ${data.text_result.documents.length} relevant document(s)</p>`;
                
                data.text_result.documents.forEach((doc, index) => {
                    const score = data.text_result.similarity_scores[index] || 0;
                    html += `
                        <div class="document-card">
                            <h4>${escapeHtml(doc.title || 'Document ' + (index + 1))}</h4>
                            <p>${escapeHtml(doc.content || '')}</p>
                            <div class="meta">
                                ${doc.category ? `<span>📁 ${escapeHtml(doc.category)}</span> • ` : ''}
                                <span class="similarity-score">Match: ${(score * 100).toFixed(0)}%</span>
                                ${doc.tags ? ` • <span>🏷️ ${escapeHtml(doc.tags.join(', '))}</span>` : ''}
                            </div>
                        </div>
                    `;
                });
            }

            resultArea.innerHTML = html;
        }

        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }

        function showToast(message, type = 'success') {
            const toast = document.createElement('div');
            toast.className = 'toast';
            toast.textContent = message;
            if (type === 'warning') {
                toast.style.background = '#f59e0b';
            }
            document.body.appendChild(toast);
            
            setTimeout(() => {
                toast.remove();
            }, 3000);
        }

        // Enter key to submit
        document.getElementById('queryInput').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                submitQuery();
            }
        });

        // Initial stats update
        updateStats();
    </script>
</body>
</html>
"""


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def home():
    """Serve the interactive web app"""
    return HTML_TEMPLATE


@app.post("/query", response_model=RouterResponse)
async def query(request: QueryRequest):
    """Process query and route to appropriate backend"""
    start_time = time.time()
    
    try:
        # Classify query
        query_type, confidence = classifier.classify(request.query)
        
        sql_result = None
        text_result = None
        
        if query_type == 'sql':
            # Generate and execute SQL
            sql_query = classifier.generate_sql(request.query)
            db_result = db.execute_query(sql_query)
            
            if db_result['success']:
                sql_result = SQLResult(
                    sql_query=sql_query,
                    results=db_result['rows'][:request.max_results],
                    row_count=db_result['row_count'],
                    execution_time_ms=db_result['execution_time_ms']
                )
            else:
                sql_result = SQLResult(
                    sql_query=sql_query,
                    results=[{"error": db_result.get('error', 'Unknown error')}],
                    row_count=0,
                    execution_time_ms=db_result['execution_time_ms']
                )
        else:
            # Search vector store
            search_result = vector_store.search(request.query, request.max_results)
            
            if search_result['success']:
                text_result = TextResult(
                    documents=search_result['documents'][:request.max_results],
                    similarity_scores=search_result['similarity_scores'][:request.max_results],
                    search_time_ms=search_result['search_time_ms']
                )
            else:
                text_result = TextResult(
                    documents=[{"error": search_result.get('error', 'Unknown error')}],
                    similarity_scores=[],
                    search_time_ms=search_result['search_time_ms']
                )
        
        processing_time = (time.time() - start_time) * 1000
        
        return RouterResponse(
            query_type=query_type,
            sql_result=sql_result,
            text_result=text_result,
            confidence_score=confidence,
            processing_time_ms=processing_time
        )
        
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        return RouterResponse(
            query_type='text',
            confidence_score=0.0,
            processing_time_ms=processing_time,
            text_result=TextResult(
                documents=[{"error": str(e)}],
                similarity_scores=[],
                search_time_ms=0
            )
        )


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "database": "connected",
        "vector_store": "ready",
        "timestamp": datetime.now().isoformat()
    }


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("🧠 Intelligent Query Router - Web Application")
    print("=" * 60)
    print(f"📊 Database initialized with sample data")
    print(f"📚 Knowledge base loaded with {len(vector_store.documents)} documents")
    print(f"🌐 Open http://localhost:8000 in your browser")
    print("=" * 60)
    
    uvicorn.run(
        "web_app:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )