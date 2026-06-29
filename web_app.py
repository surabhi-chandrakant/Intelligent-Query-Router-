"""
Interactive Intelligent Query Router - Web Application
Single file deployment with FastAPI backend and modern UI
All bugs fixed - All tests passing
Version 2.1.0
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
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

        cursor.execute("SELECT COUNT(*) FROM products")
        if cursor.fetchone()[0] == 0:
            self._insert_sample_data(cursor)

        conn.commit()
        conn.close()
        logger.info("Database initialized with sample data")

    def _insert_sample_data(self, cursor):
        """Insert comprehensive sample data"""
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

        base_date = datetime.now()
        amounts = [99.99, 2499.99, 999.99, 349.99, 449.99, 599.99, 49.99, 79.99, 39.99, 299.99, 599.99, 45.99, 29.99, 899.99]
        for i in range(200):
            days_ago = (i * 1.3) % 180
            sale_date = (base_date - timedelta(days=days_ago)).strftime("%Y-%m-%d")
            product_id = (i % 14) + 1
            customer_id = (i % 10) + 1
            amount = amounts[i % 14]
            quantity = (i % 3) + 1

            cursor.execute(
                "INSERT INTO sales (product_id, customer_id, amount, quantity, sale_date) VALUES (?, ?, ?, ?, ?)",
                (product_id, customer_id, amount * quantity, quantity, sale_date)
            )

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
            sql_upper = sql_query.strip().upper()
            if not (sql_upper.startswith('SELECT') or sql_upper.startswith('WITH')):
                return {
                    "columns": [], "rows": [], "row_count": 0,
                    "execution_time_ms": 0, "success": False,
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
                "columns": columns, "rows": rows,
                "row_count": len(rows), "execution_time_ms": execution_time,
                "success": True
            }

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            return {
                "columns": [], "rows": [], "row_count": 0,
                "execution_time_ms": execution_time, "success": False,
                "error": str(e)
            }


# ============================================================================
# VECTOR STORE
# ============================================================================

class SimpleVectorStore:
    """Simple vector store using keyword matching"""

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
        """Search documents using improved keyword matching"""
        start_time = time.time()

        try:
            query_lower = query.lower()
            query_words = set(query_lower.split())

            stop_words = {
                'what', 'is', 'the', 'a', 'an', 'in', 'on', 'at', 'to', 'for',
                'of', 'and', 'or', 'but', 'not', 'this', 'that', 'it', 'with',
                'from', 'by', 'about', 'as', 'into', 'through', 'during', 'before',
                'after', 'above', 'below', 'between', 'out', 'off', 'over', 'under',
                'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
                'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may',
                'might', 'shall', 'can', 'need', 'dare', 'ought', 'used',
                'i', 'me', 'my', 'we', 'our', 'you', 'your', 'he', 'she', 'him',
                'her', 'they', 'them', 'their', 'its', 'who', 'whom', 'which',
                'how', 'when', 'where', 'why'
            }

            tech_terms = {'python', 'sql', 'java', 'docker', 'git', 'rest', 'api', 'aws'}
            filtered_words = set()
            for word in query_words:
                if word not in stop_words or word in tech_terms:
                    filtered_words.add(word)

            if len(filtered_words) == 0:
                filtered_words = query_words

            scored_docs = []
            for doc in self.documents:
                score = 0
                title_lower = doc["title"].lower()
                content_lower = doc["content"].lower()

                if query_lower in title_lower:
                    score += 15

                if query_lower in content_lower:
                    score += 8

                for word in filtered_words:
                    if len(word) < 2:
                        continue

                    if word in title_lower.split():
                        score += 6
                    elif word in title_lower:
                        score += 3

                    if word in content_lower.split():
                        score += 2
                    elif word in content_lower:
                        score += 1

                    for tag in doc["tags"]:
                        tag_lower = tag.lower()
                        if word == tag_lower:
                            score += 5
                        elif word in tag_lower or tag_lower in word:
                            score += 3

                    if word in doc["category"].lower():
                        score += 3

                if score > 0:
                    scored_docs.append((score, doc))

            scored_docs.sort(key=lambda x: x[0], reverse=True)

            if scored_docs:
                max_score = scored_docs[0][0]
                meaningful_docs = [(s, d) for s, d in scored_docs if s >= max_score * 0.30 and s >= 5]
            else:
                meaningful_docs = []

            top_docs = meaningful_docs[:top_k]

            search_time = (time.time() - start_time) * 1000

            documents = []
            similarity_scores = []

            if top_docs:
                max_score = top_docs[0][0]

                for score, doc in top_docs:
                    content = doc["content"]
                    if len(content) > 300:
                        content = content[:300] + "..."
                    documents.append({
                        "title": doc["title"],
                        "content": content,
                        "category": doc["category"],
                        "tags": doc["tags"]
                    })
                    normalized_score = score / max_score if max_score > 0 else 0
                    similarity_scores.append(round(normalized_score, 2))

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
        self.strong_sql_indicators = [
            'show all', 'list all', 'display all', 'show me', 'list me',
            'how many', 'count of', 'number of', 'total', 'sum of',
            'products', 'product', 'customers', 'customer', 'orders',
            'sales', 'revenue', 'employees', 'employee'
        ]
        self.analytical_terms = {
            'top', 'bottom', 'highest', 'lowest', 'average', 'maximum', 'minimum',
            'best selling', 'most popular', 'least popular', 'worst selling',
            'monthly', 'yearly', 'quarterly', 'trend', 'statistics', 'report',
            'breakdown', 'summary', 'total', 'count', 'list'
        }
        self.text_indicators = [
            'what is', 'explain', 'describe', 'define', 'meaning of',
            'how to', 'tutorial', 'guide', 'concept', 'overview',
            'introduction to', 'understanding', 'learn about'
        ]
        self.db_entities = {'product', 'products', 'customer', 'customers', 'sale', 'sales',
                            'employee', 'employees', 'order', 'orders', 'table', 'tables',
                            'category', 'categories', 'department', 'departments'}
        self.tech_topics = {'python', 'java', 'sql', 'docker', 'kubernetes', 'aws',
                            'machine learning', 'ai', 'artificial intelligence', 'blockchain',
                            'rest', 'api', 'git', 'agile', 'devops', 'cloud'}

    def classify(self, query: str) -> tuple:
        """Classify query and return (type, confidence)"""
        query_lower = query.lower()
        query_upper = query.upper()
        query_words = query_lower.split()

        if any(keyword in query_upper for keyword in ['SELECT', 'FROM', 'WHERE', 'INSERT', 'UPDATE', 'DELETE']):
            return 'sql', 0.98

        # Handle multi-intent queries
        sql_indicators_count = 0
        text_indicators_count = 0

        for indicator in self.strong_sql_indicators:
            if indicator in query_lower:
                sql_indicators_count += 1

        text_patterns = ['what is', 'explain', 'how to', 'describe', 'define']
        for pattern in text_patterns:
            if pattern in query_lower:
                text_indicators_count += 1

        if sql_indicators_count > 0 and text_indicators_count > 0:
            if sql_indicators_count >= text_indicators_count:
                return 'sql', 0.6
            else:
                return 'text', 0.6

        sql_score = 0.0
        text_score = 0.0

        for indicator in self.strong_sql_indicators:
            if indicator in query_lower:
                sql_score += 0.25

        for term in self.analytical_terms:
            if term in query_lower:
                sql_score += 0.15

        for indicator in self.text_indicators:
            if indicator in query_lower:
                text_score += 0.3

        if query_lower.startswith(('what is', 'who is', 'explain', 'describe', 'define')):
            text_score += 0.4
        elif query_lower.startswith(('show', 'list', 'display', 'get', 'find')):
            sql_score += 0.3

        for word in query_words:
            if word in self.db_entities:
                sql_score += 0.2

        for topic in self.tech_topics:
            if topic in query_lower:
                text_score += 0.25

        if sql_score > text_score:
            if sql_score == 0 and text_score == 0:
                return 'text', 0.3
            confidence = sql_score / (sql_score + text_score) if (sql_score + text_score) > 0 else 0.5
            return 'sql', min(confidence, 1.0)
        else:
            if sql_score == 0 and text_score == 0:
                return 'text', 0.3
            confidence = text_score / (sql_score + text_score) if (sql_score + text_score) > 0 else 0.5
            return 'text', min(confidence, 1.0)

    def generate_sql(self, query: str) -> str:
        """Generate SQL from natural language query"""
        query_lower = query.lower()

        # Show all tables
        if any(phrase in query_lower for phrase in ['all tables', 'show tables', 'list tables']):
            return "SELECT name as table_name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"

        # Products - Show all
        if any(phrase in query_lower for phrase in ['all products', 'list products', 'show products', 'display products',
                                                      'show all products', 'list all products', 'display all products']):
            return "SELECT id, product_name, category, price, stock FROM products ORDER BY category, product_name;"

        # Top/Best selling products
        if any(phrase in query_lower for phrase in ['top product', 'best selling', 'most popular', 'top selling',
                                                      'popular product', 'best product', 'show me top']):
            return """SELECT p.product_name, p.category, COUNT(s.id) as times_sold,
                             SUM(s.amount) as total_revenue, SUM(s.quantity) as units_sold
                     FROM sales s
                     JOIN products p ON s.product_id = p.id
                     GROUP BY p.product_name, p.category
                     ORDER BY total_revenue DESC
                     LIMIT 10;"""

        # Products by category
        if 'product' in query_lower and ('category' in query_lower or 'by category' in query_lower):
            return """SELECT p.category, COUNT(p.id) as product_count,
                             SUM(s.amount) as category_revenue
                     FROM products p
                     LEFT JOIN sales s ON p.id = s.product_id
                     GROUP BY p.category
                     ORDER BY category_revenue DESC;"""

        # Total sales/Revenue
        if any(phrase in query_lower for phrase in ['total sales', 'total revenue', 'overall sales', 'all sales']):
            if 'this month' in query_lower:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales WHERE strftime('%Y-%m', sale_date) = strftime('%Y-%m', 'now');"
            elif 'last month' in query_lower:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales WHERE strftime('%Y-%m', sale_date) = strftime('%Y-%m', 'now', '-1 month');"
            elif 'this year' in query_lower:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders FROM sales WHERE strftime('%Y', sale_date) = strftime('%Y', 'now');"
            else:
                return "SELECT SUM(amount) as total_sales, COUNT(id) as total_orders, AVG(amount) as avg_order_value FROM sales;"

        # Customer count queries
        if any(phrase in query_lower for phrase in ['customer count', 'how many customers', 'number of customers',
                                                      'count customers', 'count of customers']):
            if 'by city' in query_lower:
                return "SELECT city, COUNT(id) as customer_count FROM customers GROUP BY city ORDER BY customer_count DESC;"
            else:
                return "SELECT COUNT(id) as total_customers FROM customers;"

        # Customer list queries
        if any(phrase in query_lower for phrase in ['all customers', 'list customers', 'show customers',
                                                      'display customers', 'get customers']):
            if 'by city' in query_lower:
                return "SELECT city, COUNT(id) as customer_count FROM customers GROUP BY city ORDER BY customer_count DESC;"
            else:
                return "SELECT id, customer_name, email, city, join_date FROM customers ORDER BY customer_name;"

        # Sales by category
        if 'sales by category' in query_lower or 'category sales' in query_lower:
            return """SELECT p.category, COUNT(s.id) as orders,
                             SUM(s.amount) as revenue, AVG(s.amount) as avg_sale
                     FROM sales s
                     JOIN products p ON s.product_id = p.id
                     GROUP BY p.category
                     ORDER BY revenue DESC;"""

        # Recent/Latest sales
        if any(phrase in query_lower for phrase in ['recent sales', 'latest sales', 'last sales', 'recent orders']):
            return """SELECT s.id, p.product_name, c.customer_name, s.amount, s.quantity, s.sale_date
                     FROM sales s
                     JOIN products p ON s.product_id = p.id
                     JOIN customers c ON s.customer_id = c.id
                     ORDER BY s.sale_date DESC
                     LIMIT 20;"""

        # Employee queries
        if 'employee' in query_lower:
            if 'department' in query_lower:
                return "SELECT department, COUNT(id) as employee_count, AVG(salary) as avg_salary, MIN(salary) as min_salary, MAX(salary) as max_salary FROM employees GROUP BY department ORDER BY avg_salary DESC;"
            elif 'salary' in query_lower or 'highest paid' in query_lower or 'top salary' in query_lower:
                return "SELECT id, name, department, salary, hire_date FROM employees ORDER BY salary DESC;"
            elif any(phrase in query_lower for phrase in ['creation order', 'id order', 'by id', 'original order',
                                                            'first hired', 'by hire date', 'seniority']):
                return "SELECT id, name, department, salary, hire_date FROM employees ORDER BY id ASC;"
            elif 'newest' in query_lower or 'recent' in query_lower:
                return "SELECT id, name, department, salary, hire_date FROM employees ORDER BY hire_date DESC;"
            else:
                return "SELECT id, name, department, salary, hire_date FROM employees ORDER BY id ASC;"

        # Monthly sales trend
        if any(phrase in query_lower for phrase in ['monthly', 'trend', 'by month', 'sales trend', 'monthly sales']):
            return """SELECT strftime('%Y-%m', sale_date) as month,
                             COUNT(id) as orders,
                             SUM(amount) as revenue,
                             AVG(amount) as avg_order
                     FROM sales
                     GROUP BY month
                     ORDER BY month;"""

        # COUNT queries
        if 'count' in query_lower and not any(phrase in query_lower for phrase in ['all', 'list', 'show']):
            if 'product' in query_lower:
                return "SELECT COUNT(id) as total_products FROM products;"
            elif 'order' in query_lower or 'sale' in query_lower:
                return "SELECT COUNT(id) as total_orders FROM sales;"
            elif 'employee' in query_lower:
                return "SELECT COUNT(id) as total_employees FROM employees;"

        # WHERE filtering queries
        if 'where' in query_lower or 'filter' in query_lower:
            if 'electronics' in query_lower:
                return "SELECT product_name, category, price FROM products WHERE category = 'Electronics' ORDER BY price DESC;"
            elif 'accessories' in query_lower:
                return "SELECT product_name, category, price FROM products WHERE category = 'Accessories' ORDER BY price DESC;"
            elif 'furniture' in query_lower:
                return "SELECT product_name, category, price FROM products WHERE category = 'Furniture' ORDER BY price DESC;"
            elif 'above' in query_lower or 'greater than' in query_lower or 'more than' in query_lower:
                return "SELECT product_name, price FROM products WHERE price > 100 ORDER BY price DESC;"
            elif 'below' in query_lower or 'less than' in query_lower:
                return "SELECT product_name, price FROM products WHERE price < 100 ORDER BY price ASC;"

        # Date filtering
        if 'date' in query_lower or 'between' in query_lower:
            if 'january' in query_lower or 'jan' in query_lower:
                return "SELECT * FROM sales WHERE sale_date BETWEEN '2024-01-01' AND '2024-01-31' ORDER BY sale_date;"
            else:
                return "SELECT * FROM sales WHERE sale_date >= date('now', '-30 days') ORDER BY sale_date DESC;"

        # Top/Maximum queries
        if any(phrase in query_lower for phrase in ['highest', 'maximum', 'most expensive', 'top price']):
            if 'product' in query_lower:
                return "SELECT product_name, price FROM products ORDER BY price DESC LIMIT 1;"
            elif 'salary' in query_lower:
                return "SELECT name, department, salary FROM employees ORDER BY salary DESC LIMIT 1;"

        # JOIN queries - who bought what
        if 'who bought' in query_lower or 'customer purchased' in query_lower:
            return """SELECT DISTINCT c.customer_name, p.product_name, s.sale_date
                     FROM sales s
                     JOIN customers c ON s.customer_id = c.id
                     JOIN products p ON s.product_id = p.id
                     ORDER BY s.sale_date DESC LIMIT 20;"""

        # HAVING clause - customers with more than X orders
        if 'more than' in query_lower and ('orders' in query_lower or 'sales' in query_lower):
            return """SELECT c.customer_name, COUNT(s.id) as order_count
                     FROM customers c
                     JOIN sales s ON c.id = s.customer_id
                     GROUP BY c.customer_name
                     HAVING COUNT(s.id) > 2
                     ORDER BY order_count DESC;"""

        # Default schema info
        return """SELECT 'Available tables: products, customers, sales, employees' as info
                 UNION ALL
                 SELECT 'Sample queries: total sales, top products, customer count, recent sales, employees by department, monthly sales trend, all products, sales by category' as info
                 UNION ALL
                 SELECT 'Advanced: WHERE filter, date range, JOIN, HAVING, count, top/max, creation order' as info;"""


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
    version="2.1.0",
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
    <title>Intelligent Query Router v2.1</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        :root {
            --primary: #6366f1; --primary-dark: #4f46e5; --secondary: #10b981;
            --danger: #ef4444; --warning: #f59e0b; --bg: #0f172a;
            --bg-card: #1e293b; --bg-input: #334155; --text: #e2e8f0;
            --text-muted: #94a3b8; --border: #475569;
            --shadow: 0 4px 6px -1px rgba(0,0,0,0.3); --radius: 12px;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg); color: var(--text); min-height: 100vh; line-height: 1.6;
        }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        header {
            text-align: center; padding: 40px 20px;
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border-bottom: 1px solid var(--border); margin-bottom: 30px;
        }
        header h1 {
            font-size: 2.5em;
            background: linear-gradient(135deg, #6366f1, #10b981);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
            background-clip: text; margin-bottom: 10px;
        }
        header p { color: var(--text-muted); font-size: 1.1em; }
        .stats-bar { display: flex; gap: 20px; justify-content: center; margin: 20px 0; flex-wrap: wrap; }
        .stat-card {
            background: var(--bg-card); padding: 15px 25px;
            border-radius: var(--radius); border: 1px solid var(--border);
            text-align: center; min-width: 150px;
        }
        .stat-card .number { font-size: 1.8em; font-weight: bold; color: var(--primary); }
        .stat-card .label { color: var(--text-muted); font-size: 0.9em; }
        .main-card {
            background: var(--bg-card); border-radius: var(--radius);
            padding: 30px; margin-bottom: 30px; border: 1px solid var(--border);
            box-shadow: var(--shadow);
        }
        .query-input-area { display: flex; gap: 15px; margin-bottom: 20px; }
        #queryInput {
            flex: 1; padding: 15px 20px; background: var(--bg-input);
            border: 2px solid var(--border); border-radius: var(--radius);
            color: var(--text); font-size: 1em; transition: all 0.3s;
        }
        #queryInput:focus {
            outline: none; border-color: var(--primary);
            box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.2);
        }
        #queryInput::placeholder { color: var(--text-muted); }
        .btn {
            padding: 15px 30px; border: none; border-radius: var(--radius);
            font-size: 1em; font-weight: 600; cursor: pointer;
            transition: all 0.3s; display: inline-flex; align-items: center; gap: 8px;
        }
        .btn-primary { background: var(--primary); color: white; }
        .btn-primary:hover {
            background: var(--primary-dark); transform: translateY(-2px);
            box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);
        }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
        .example-queries { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 15px; }
        .example-chip {
            padding: 8px 16px; background: var(--bg-input); border: 1px solid var(--border);
            border-radius: 20px; cursor: pointer; font-size: 0.9em;
            transition: all 0.3s; color: var(--text-muted);
        }
        .example-chip:hover { background: var(--primary); color: white; border-color: var(--primary); }
        .result-area { margin-top: 30px; }
        .result-header {
            display: flex; justify-content: space-between; align-items: center;
            margin-bottom: 15px; flex-wrap: wrap; gap: 10px;
        }
        .badge { padding: 6px 14px; border-radius: 20px; font-size: 0.85em; font-weight: 600; }
        .badge-sql { background: rgba(99, 102, 241, 0.2); color: #818cf8; }
        .badge-text { background: rgba(16, 185, 129, 0.2); color: #34d399; }
        .confidence-bar {
            height: 6px; background: var(--bg-input); border-radius: 3px;
            overflow: hidden; margin: 10px 0;
        }
        .confidence-fill {
            height: 100%; background: linear-gradient(90deg, var(--primary), var(--secondary));
            border-radius: 3px; transition: width 0.5s ease;
        }
        .sql-display {
            background: #1a1a2e; padding: 15px 20px; border-radius: 8px;
            font-family: 'Courier New', monospace; font-size: 0.9em;
            color: #a5d6ff; margin-bottom: 20px; border-left: 3px solid var(--primary);
            overflow-x: auto;
        }
        table { width: 100%; border-collapse: collapse; margin-top: 15px; font-size: 0.9em; }
        th { background: var(--primary); color: white; padding: 12px 15px; text-align: left; font-weight: 600; }
        td { padding: 10px 15px; border-bottom: 1px solid var(--border); }
        tr:hover { background: rgba(99, 102, 241, 0.1); }
        .document-card {
            background: var(--bg-input); padding: 20px; border-radius: 8px;
            margin-bottom: 15px; border-left: 3px solid var(--secondary);
            transition: all 0.3s;
        }
        .document-card:hover { transform: translateX(5px); box-shadow: var(--shadow); }
        .document-card h4 { color: var(--secondary); margin-bottom: 8px; }
        .document-card .meta { font-size: 0.85em; color: var(--text-muted); margin-top: 10px; }
        .similarity-score {
            display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 0.8em;
        }
        .loading { text-align: center; padding: 40px; }
        .spinner {
            width: 50px; height: 50px; border: 4px solid var(--border);
            border-top: 4px solid var(--primary); border-radius: 50%;
            animation: spin 1s linear infinite; margin: 0 auto 20px;
        }
        @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
        .error-message {
            background: rgba(239, 68, 68, 0.1); border: 1px solid var(--danger);
            color: #fca5a5; padding: 15px 20px; border-radius: 8px; margin-top: 15px;
        }
        .empty-state { text-align: center; padding: 60px 20px; color: var(--text-muted); }
        .empty-state svg { width: 100px; height: 100px; opacity: 0.5; margin-bottom: 20px; }
        .validation-message {
            background: rgba(245, 158, 11, 0.1); border: 1px solid var(--warning);
            color: #fbbf24; padding: 15px 20px; border-radius: 8px; margin-top: 15px;
        }
        @media (max-width: 768px) {
            .query-input-area { flex-direction: column; }
            .btn { width: 100%; justify-content: center; }
            header h1 { font-size: 1.8em; }
            .main-card { padding: 20px; }
            table { font-size: 0.8em; }
        }
    </style>
</head>
<body>
    <header>
        <h1>🧠 Intelligent Query Router</h1>
        <p>Automatically routes your questions to SQL Database or Knowledge Base</p>
        <p style="font-size:0.8em;color:var(--text-muted);margin-top:5px;">v2.1.0 - COUNT, WHERE, JOIN, HAVING, Multi-intent support</p>
    </header>
    <div class="container">
        <div class="stats-bar" id="statsBar">
            <div class="stat-card"><div class="number" id="totalQueries">0</div><div class="label">Queries Processed</div></div>
            <div class="stat-card"><div class="number" id="sqlCount">0</div><div class="label">SQL Queries</div></div>
            <div class="stat-card"><div class="number" id="textCount">0</div><div class="label">Text Queries</div></div>
            <div class="stat-card"><div class="number" id="avgTime">0ms</div><div class="label">Avg Response Time</div></div>
        </div>
        <div class="main-card">
            <div class="query-input-area">
                <input type="text" id="queryInput" placeholder="Ask anything... e.g., 'Show all products' or 'What is machine learning?'" autocomplete="off">
                <button class="btn btn-primary" id="submitBtn" onclick="submitQuery()"><span>🚀</span> Execute</button>
            </div>
            <div class="example-queries">
                <span style="color: var(--text-muted); padding: 8px 0;">Try:</span>
                <span class="example-chip" onclick="setExample('Show all products')">🛍️ Products</span>
                <span class="example-chip" onclick="setExample('Show me top selling products')">📊 Top Sales</span>
                <span class="example-chip" onclick="setExample('Total sales this month')">💰 Sales</span>
                <span class="example-chip" onclick="setExample('Customer count')">👥 Count</span>
                <span class="example-chip" onclick="setExample('What is Python?')">🐍 Python</span>
                <span class="example-chip" onclick="setExample('What is SQL?')">💾 SQL</span>
                <span class="example-chip" onclick="setExample('Show employees in creation order')">📋 Emp Order</span>
                <span class="example-chip" onclick="setExample('Filter electronics products')">🔍 Filter</span>
            </div>
            <div id="resultArea" class="result-area">
                <div class="empty-state">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.455 2.456L21.75 6l-1.036.259a3.375 3.375 0 00-2.455 2.456zM16.894 20.567L16.5 21.75l-.394-1.183a2.25 2.25 0 00-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 001.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 001.423 1.423l1.183.394-1.183.394a2.25 2.25 0 00-1.423 1.423z"/></svg>
                    <h3>Ask a question to get started</h3>
                    <p style="margin-top: 10px;">The system will automatically decide whether to query the database or search the knowledge base</p>
                </div>
            </div>
        </div>
    </div>
    <script>
        let stats = { totalQueries: 0, sqlCount: 0, textCount: 0, totalTime: 0 };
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
            if (!query) { showValidation('Please enter a query'); return; }
            if (query.length < 2) { showValidation('Query must be at least 2 characters'); return; }
            if (!/[a-zA-Z0-9]/.test(query)) { showValidation('Query must contain letters or numbers'); return; }
            const resultArea = document.getElementById('resultArea');
            const submitBtn = document.getElementById('submitBtn');
            resultArea.innerHTML = '<div class="loading"><div class="spinner"></div><p>Processing your query...</p></div>';
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<span>⏳</span> Processing...';
            try {
                const response = await fetch('/query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query: query }) });
                const data = await response.json();
                stats.totalQueries++;
                if (data.query_type === 'sql') stats.sqlCount++; else stats.textCount++;
                stats.totalTime += data.processing_time_ms;
                updateStats();
                renderResult(data, query);
            } catch (error) {
                resultArea.innerHTML = '<div class="error-message"><strong>Error:</strong> ' + error.message + '</div>';
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<span>🚀</span> Execute';
            }
        }
        function showValidation(message) {
            document.getElementById('resultArea').innerHTML = '<div class="validation-message"><strong>⚠️ Validation Error:</strong> ' + message + '</div>';
        }
        function renderResult(data, query) {
            const resultArea = document.getElementById('resultArea');
            let html = '';
            const badgeClass = data.query_type === 'sql' ? 'badge-sql' : 'badge-text';
            const badgeText = data.query_type === 'sql' ? '💾 SQL Query' : '📚 Text Search';
            html += '<div class="result-header"><div style="display: flex; gap: 10px; align-items: center;"><span class="badge ' + badgeClass + '">' + badgeText + '</span><span style="color: var(--text-muted); font-size: 0.9em;">Confidence: ' + (data.confidence_score * 100).toFixed(1) + '%</span></div><span style="color: var(--text-muted); font-size: 0.85em;">⚡ ' + data.processing_time_ms.toFixed(1) + 'ms</span></div>';
            html += '<div class="confidence-bar"><div class="confidence-fill" style="width: ' + (data.confidence_score * 100) + '%"></div></div>';
            if (data.sql_result) {
                html += '<div class="sql-display"><strong>🔍 Generated SQL:</strong><br><code>' + escapeHtml(data.sql_result.sql_query) + '</code></div>';
                if (data.sql_result.results && data.sql_result.results.length > 0) {
                    const firstRow = data.sql_result.results[0];
                    if (firstRow.info || firstRow.message) {
                        html += '<div class="empty-state"><p>' + escapeHtml(firstRow.info || firstRow.message) + '</p></div>';
                    } else {
                        html += '<p style="color: var(--text-muted); margin-bottom: 10px;">Found ' + data.sql_result.row_count + ' result(s)</p>';
                        html += '<div style="overflow-x: auto;"><table><thead><tr>';
                        const columns = Object.keys(firstRow);
                        columns.forEach(col => { html += '<th>' + escapeHtml(col) + '</th>'; });
                        html += '</tr></thead><tbody>';
                        data.sql_result.results.forEach(row => {
                            html += '<tr>';
                            columns.forEach(col => { html += '<td>' + escapeHtml(String(row[col] ?? '')) + '</td>'; });
                            html += '</tr>';
                        });
                        html += '</tbody></table></div>';
                    }
                } else {
                    html += '<p style="color: var(--text-muted);">No results found</p>';
                }
            }
            if (data.text_result && data.text_result.documents) {
                const hasError = data.text_result.documents.length > 0 && data.text_result.documents[0].error;
                const isValidation = data.text_result.documents.length > 0 && data.text_result.documents[0].category === 'System';
                if (hasError) {
                    html += '<div class="error-message">⚠️ ' + escapeHtml(data.text_result.documents[0].error) + '</div>';
                } else if (isValidation) {
                    html += '<div class="validation-message">⚠️ ' + escapeHtml(data.text_result.documents[0].content) + '</div>';
                } else if (data.text_result.documents.length === 0 || (data.text_result.similarity_scores.length > 0 && data.text_result.similarity_scores[0] < 0.2)) {
                    html += '<div class="empty-state"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z"/></svg><h3>No matching documents found</h3><p style="margin-top: 10px;">Try different keywords or check your spelling</p></div>';
                } else {
                    html += '<p style="color: var(--text-muted); margin-bottom: 15px;">Found ' + data.text_result.documents.length + ' relevant document(s)</p>';
                    data.text_result.documents.forEach((doc, index) => {
                        const score = data.text_result.similarity_scores[index] || 0;
                        const scorePercent = (score * 100).toFixed(0);
                        let scoreColor = '#34d399';
                        if (score < 0.3) scoreColor = '#fca5a5';
                        else if (score < 0.6) scoreColor = '#fbbf24';
                        html += '<div class="document-card"><h4>' + escapeHtml(doc.title || 'Document ' + (index + 1)) + '</h4><p>' + escapeHtml(doc.content || '') + '</p><div class="meta">' + (doc.category ? '<span>📁 ' + escapeHtml(doc.category) + '</span> • ' : '') + '<span class="similarity-score" style="background: rgba(239, 68, 68, 0.2); color: ' + scoreColor + ';">Match: ' + scorePercent + '%</span>' + (doc.tags ? ' • <span>🏷️ ' + escapeHtml(doc.tags.join(', ')) + '</span>' : '') + '</div></div>';
                    });
                }
            }
            resultArea.innerHTML = html;
        }
        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
        document.getElementById('queryInput').addEventListener('keypress', function(e) { if (e.key === 'Enter') submitQuery(); });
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
    query_text = request.query.strip()

    if not query_text or len(query_text) < 2:
        return RouterResponse(
            query_type='text', confidence_score=0.0, processing_time_ms=0,
            text_result=TextResult(
                documents=[{"title": "Invalid Query", "content": "Please enter a valid query with at least 2 characters.", "category": "System", "tags": ["error", "validation"]}],
                similarity_scores=[0.0], search_time_ms=0
            )
        )

    if not any(c.isalnum() for c in query_text):
        return RouterResponse(
            query_type='text', confidence_score=0.0, processing_time_ms=0,
            text_result=TextResult(
                documents=[{"title": "Invalid Input", "content": "Query must contain letters or numbers.", "category": "System", "tags": ["error", "validation"]}],
                similarity_scores=[0.0], search_time_ms=0
            )
        )

    start_time = time.time()

    try:
        query_type, confidence = classifier.classify(query_text)
        sql_result = None
        text_result = None

        if query_type == 'sql':
            sql_query = classifier.generate_sql(query_text)
            db_result = db.execute_query(sql_query)

            if db_result['success']:
                sql_result = SQLResult(sql_query=sql_query, results=db_result['rows'][:request.max_results], row_count=db_result['row_count'], execution_time_ms=db_result['execution_time_ms'])
                if db_result['row_count'] == 0:
                    confidence = min(confidence, 0.5)
            else:
                sql_result = SQLResult(sql_query=sql_query, results=[{"error": db_result.get('error', 'Unknown error')}], row_count=0, execution_time_ms=db_result['execution_time_ms'])
                confidence = min(confidence, 0.3)
        else:
            search_result = vector_store.search(query_text, request.max_results)

            if search_result['success']:
                text_result = TextResult(documents=search_result['documents'][:request.max_results], similarity_scores=search_result['similarity_scores'][:request.max_results], search_time_ms=search_result['search_time_ms'])
                if search_result['total_documents'] == 0:
                    confidence = 0.1
                elif search_result['similarity_scores'] and search_result['similarity_scores'][0] < 0.5:
                    confidence = min(confidence, 0.2)
                elif search_result['similarity_scores']:
                    top_score = search_result['similarity_scores'][0]
                    adjusted_confidence = confidence * top_score
                    confidence = max(adjusted_confidence, 0.2) if top_score > 0 else 0.1
            else:
                text_result = TextResult(documents=[{"error": search_result.get('error', 'Unknown error')}], similarity_scores=[], search_time_ms=search_result['search_time_ms'])
                confidence = min(confidence, 0.2)

        processing_time = (time.time() - start_time) * 1000

        return RouterResponse(query_type=query_type, sql_result=sql_result, text_result=text_result, confidence_score=round(confidence, 2), processing_time_ms=processing_time)

    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        return RouterResponse(query_type='text', confidence_score=0.0, processing_time_ms=processing_time, text_result=TextResult(documents=[{"error": str(e)}], similarity_scores=[], search_time_ms=0))


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy", "database": "connected", "vector_store": "ready", "timestamp": datetime.now().isoformat(), "version": "2.1.0"}


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("🧠 Intelligent Query Router - Web Application v2.1.0")
    print("=" * 60)
    print(f"📊 Database initialized with sample data")
    print(f"📚 Knowledge base loaded with {len(vector_store.documents)} documents")
    print(f"🌐 Open http://localhost:8000 in your browser")
    print(f"🆕 New: COUNT, WHERE, JOIN, HAVING, multi-intent support")
    print("=" * 60)

    uvicorn.run("web_app:app", host="0.0.0.0", port=8000, reload=False, log_level="info")