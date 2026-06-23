
# 🧠 Intelligent Query Router

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An intelligent query routing system that automatically classifies user queries and routes them to either a **SQL Database** (for structured data queries) or a **Knowledge Base** (for unstructured text searches). Features a modern, interactive web interface for real-time query processing.

> **🔗 GitHub Repository:** [https://github.com/surabhi-chandrakant/Intelligent-Query-Router-.git](https://github.com/surabhi-chandrakant/Intelligent-Query-Router-.git)

---

## 📑 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [System Design](#system-design)
- [Tech Stack](#tech-stack)
- [Installation](#installation)
- [Usage](#usage)
- [API Endpoints](#api-endpoints)
- [How It Works](#how-it-works)
- [Project Structure](#project-structure)
- [Limitations](#limitations)
- [Production Roadmap](#production-roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

The **Intelligent Query Router** is a smart middleware that sits between users and their data sources. Instead of forcing users to know whether their question needs SQL or a search engine, this system automatically:

1. **Classifies** the query intent (SQL vs Text)
2. **Routes** to the appropriate backend
3. **Executes** and returns formatted results
4. **Visualizes** everything in a clean web interface

### Example Queries

| User Query | Classification | Backend | Action |
|------------|---------------|---------|--------|
| "What were total sales this month?" | SQL (95% confidence) | Database | Generates & executes SQL |
| "Show me top selling products" | SQL (88% confidence) | Database | Aggregation query |
| "What is machine learning?" | Text (92% confidence) | Knowledge Base | Semantic search |
| "How many customers do we have?" | SQL (90% confidence) | Database | COUNT query |
| "Explain Docker containerization" | Text (95% confidence) | Knowledge Base | Document retrieval |

---

## Features

### ✅ Implemented Features

- **🎯 Intelligent Classification**: Multi-strategy approach to classify queries
- **💾 SQL Query Generation**: Pattern-based NL-to-SQL conversion
- **📚 Knowledge Base Search**: Keyword-based document retrieval
- **🎨 Modern Web UI**: Dark theme, responsive design, interactive elements
- **📊 Real-time Statistics**: Query counts, response times, classification distribution
- **⚡ Performance Metrics**: Confidence scores, execution times
- **🔍 SQL Transparency**: Shows generated SQL queries
- **📱 Responsive Design**: Works on desktop, tablet, and mobile
- **🚀 Single-File Deployment**: One Python file runs everything
- **🔄 Live Updates**: Dynamic UI without page reloads

### 🚧 Features Coming Soon

- LLM-powered SQL generation (GPT-4, Claude)
- Real vector embeddings (Sentence Transformers, OpenAI)
- User authentication and query history
- Multi-database support (PostgreSQL, MySQL, BigQuery)
- Advanced analytics dashboard
- Query caching with Redis
- API rate limiting
- Export results to CSV/Excel

---

## Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                           CLIENT LAYER                              │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Web Browser (HTML/CSS/JS)                  │   │
│  │                http://localhost:8000                        │   │
│  └────────────────────────┬────────────────────────────────────┘   │
└───────────────────────────┼─────────────────────────────────────────┘
                            │ HTTP/REST
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         API LAYER (FastAPI)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌────────────┐ │
│  │  GET /      │  │  POST /query│  │  GET /health│  │  CORS      │ │
│  │  (Web UI)   │  │  (Router)   │  │  (Monitor)  │  │  Middleware│ │
│  └─────────────┘  └──────┬──────┘  └─────────────┘  └────────────┘ │
└───────────────────────────┼─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       ROUTING LAYER                                 │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Query Classifier                          │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │   │
│  │  │ SQL Keywords │  │ Text Patterns│  │ Structure    │      │   │
│  │  │ Detection    │  │ Matching     │  │ Analysis     │      │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘      │   │
│  │           │                │                  │              │   │
│  │           └────────────────┼──────────────────┘              │   │
│  │                            ▼                                 │   │
│  │              ┌────────────────────────┐                     │   │
│  │              │  Classification Score  │                     │   │
│  │              │  SQL: 0.85  Text: 0.15 │                     │   │
│  │              └───────────┬────────────┘                     │   │
│  └──────────────────────────┼──────────────────────────────────┘   │
│                             │                                       │
│              ┌──────────────┴──────────────┐                       │
│              ▼                              ▼                       │
│  ┌──────────────────────┐    ┌──────────────────────┐             │
│  │    SQL ROUTE         │    │    TEXT ROUTE        │             │
│  │    (if SQL score >   │    │    (if Text score >  │             │
│  │     Text score)      │    │     SQL score)       │             │
│  └──────────┬───────────┘    └──────────┬───────────┘             │
└─────────────┼──────────────────────────┼──────────────────────────┘
              │                          │
              ▼                          ▼
┌─────────────────────────┐  ┌─────────────────────────┐
│   EXECUTION LAYER       │  │   EXECUTION LAYER       │
│                         │  │                         │
│  ┌───────────────────┐  │  │  ┌───────────────────┐  │
│  │  SQL Generator    │  │  │  │  Document Search  │  │
│  │  (Pattern Match)  │  │  │  │  (Keyword Match)  │  │
│  └────────┬──────────┘  │  │  └────────┬──────────┘  │
│           │              │  │           │              │
│           ▼              │  │           ▼              │
│  ┌───────────────────┐  │  │  ┌───────────────────┐  │
│  │  Database Engine  │  │  │  │  Knowledge Base   │  │
│  │  (SQLite)         │  │  │  │  (In-Memory)      │  │
│  └───────────────────┘  │  │  └───────────────────┘  │
└─────────────────────────┘  └─────────────────────────┘
              │                          │
              └──────────┬───────────────┘
                         ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      RESPONSE FORMATTING                            │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  • Query Type + Confidence Score                            │   │
│  │  • SQL: Generated Query + Table Results                     │   │
│  │  • Text: Matching Documents + Relevance Scores              │   │
│  │  • Performance Metrics (execution time, row count)          │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### Data Flow Diagram

```
User Input: "What were total sales this month?"
    │
    ▼
┌─────────────────┐
│  Classification │
│  Engine         │
│                 │
│  Score(SQL)=0.9 │──────┐
│  Score(Text)=0.1│      │
└─────────────────┘      │
                         ▼
              ┌──────────────────┐
              │  SQL Generator   │
              │                  │
              │  "SELECT SUM()   │
              │   FROM sales     │
              │   WHERE..."      │
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │  SQLite Database │
              │                  │
              │  Products Table  │
              │  Sales Table     │
              │  Customers Table │
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │  Results:        │
              │  total_sales:    │
              │  $45,230.50      │
              │  orders: 45      │
              └────────┬─────────┘
                       ▼
              ┌──────────────────┐
              │  JSON Response   │
              │  + Web UI Render │
              └──────────────────┘
```

---

## System Design

### Component Interaction

```mermaid
sequenceDiagram
    participant User
    participant Browser
    participant FastAPI
    participant Classifier
    participant SQLGen
    participant Database
    participant DocSearch
    participant KnowledgeBase

    User->>Browser: Types query
    Browser->>FastAPI: POST /query
    FastAPI->>Classifier: classify(query)
    
    alt SQL Route
        Classifier->>FastAPI: type=sql, confidence=0.9
        FastAPI->>SQLGen: generate_sql(query)
        SQLGen->>Database: execute_query(sql)
        Database->>FastAPI: results
        FastAPI->>Browser: JSON response
        Browser->>User: Display table results
    else Text Route
        Classifier->>FastAPI: type=text, confidence=0.85
        FastAPI->>DocSearch: search(query)
        DocSearch->>KnowledgeBase: keyword_match()
        KnowledgeBase->>FastAPI: matching documents
        FastAPI->>Browser: JSON response
        Browser->>User: Display document cards
    end
```

### Classification Algorithm

```
Input Query
    │
    ├── Strategy 1: Explicit SQL Syntax Check
    │   • Regex patterns: SELECT.*FROM, GROUP BY, etc.
    │   • Weight: 40%
    │
    ├── Strategy 2: Keyword Analysis
    │   • SQL keywords: sales, revenue, customer, total
    │   • Text keywords: what is, explain, how to
    │   • Weight: 30%
    │
    ├── Strategy 3: Structural Analysis
    │   • Query length, numbers, dates
    │   • Question patterns
    │   • Weight: 20%
    │
    └── Strategy 4: Context Adjustment
        • User role, history
        • Weight: 10%
        
    Final Score = Σ(strategy_score × weight)
```

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend Framework** | FastAPI 0.104+ | REST API server |
| **ASGI Server** | Uvicorn | High-performance server |
| **Database** | SQLite 3 | Structured data storage |
| **Vector Store** | In-Memory Dict | Document knowledge base |
| **Frontend** | HTML5/CSS3/JavaScript | Interactive web UI |
| **Styling** | CSS Variables + Flexbox | Dark theme, responsive |
| **Logging** | Loguru | Application logging |
| **Serialization** | Pydantic | Request/Response models |

---

## Installation

### Prerequisites

- Python 3.11 or higher
- pip (Python package manager)

### Setup

1. **Clone the repository**
```bash
git clone https://github.com/surabhi-chandrakant/Intelligent-Query-Router-.git
cd Intelligent-Query-Router-
```

2. **Create virtual environment**
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install fastapi uvicorn loguru
```

4. **Run the application**
```bash
python app.py
```

5. **Open your browser**
```
http://localhost:8000
```

### Docker Deployment

```bash
# Build image
docker build -t intelligent-router .

# Run container
docker run -p 8000:8000 intelligent-router
```

---

## Usage

### Web Interface

1. Open `http://localhost:8000` in your browser
2. Type a query in the search box
3. Press Enter or click "Execute"
4. View results with classification details

### API Usage

```python
import requests

# SQL Query Example
response = requests.post(
    "http://localhost:8000/query",
    json={"query": "What were the total sales this month?"}
)
print(response.json())

# Text Query Example
response = requests.post(
    "http://localhost:8000/query",
    json={"query": "Explain machine learning"}
)
print(response.json())
```

### cURL Examples

```bash
# SQL query
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "Show me top selling products"}'

# Text query
curl -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Docker?"}'

# Health check
curl "http://localhost:8000/health"
```

---

## API Endpoints

### `GET /`
Returns the interactive web application.

### `POST /query`
Route a query to appropriate backend.

**Request Body:**
```json
{
  "query": "What were total sales this month?",
  "context": {
    "user_role": "analyst"
  },
  "max_results": 10
}
```

**Response (SQL):**
```json
{
  "query_type": "sql",
  "confidence_score": 0.95,
  "processing_time_ms": 15.7,
  "sql_result": {
    "sql_query": "SELECT SUM(amount) as total_sales FROM sales WHERE...",
    "results": [
      {"total_sales": 45230.50, "total_orders": 45}
    ],
    "row_count": 1,
    "execution_time_ms": 2.3
  },
  "text_result": null
}
```

**Response (Text):**
```json
{
  "query_type": "text",
  "confidence_score": 0.92,
  "processing_time_ms": 12.3,
  "sql_result": null,
  "text_result": {
    "documents": [
      {
        "title": "What is Machine Learning?",
        "content": "Machine learning is a subset of AI...",
        "category": "AI & ML",
        "tags": ["AI", "machine learning"]
      }
    ],
    "similarity_scores": [0.95],
    "search_time_ms": 0.8
  }
}
```

### `GET /health`
Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "vector_store": "ready",
  "timestamp": "2024-06-23T13:00:00"
}
```

---

## Project Structure

```
Intelligent-Query-Router/
│
├── app.py                    # Main application (single file)
├── requirements.txt          # Python dependencies
├── Dockerfile               # Container configuration
├── README.md                # Documentation
│
├── demo_database.db         # Auto-generated SQLite database
│
└── (Generated at runtime)
    ├── chroma_data/         # Vector store persistence
    └── logs/                # Application logs
```

---

## Limitations

### ⚠️ Current Limitations

#### 1. **Sample Data Only**
The system currently uses pre-loaded sample data:
- **Database**: Hardcoded 200 sales records, 14 products, 10 customers, 10 employees
- **Knowledge Base**: Only 12 hardcoded articles on tech topics
- **No persistence**: Database resets on restart (recreated from scratch)
- **Not production data**: Not connected to any real business databases

#### 2. **Simple Classification**
- Uses basic keyword matching instead of ML models
- Limited to predefined keywords and patterns
- May misclassify ambiguous queries (e.g., "What is SQL?")
- No learning from past queries or user feedback

#### 3. **Pattern-Based SQL Generation**
- Uses hardcoded if/else rules, not an LLM
- Limited to ~15 predefined query templates
- Cannot handle complex joins or nested queries
- No understanding of table relationships
- Schema-specific to the sample data structure

#### 4. **Basic Text Search**
- Uses keyword matching, not semantic search
- No vector embeddings or neural search
- Cannot understand synonyms or paraphrasing
- No TF-IDF or BM25 ranking algorithm
- All documents stored in memory (limited scalability)

#### 5. **No Authentication/Security**
- No user authentication or authorization
- No API rate limiting
- No input sanitization beyond basic checks
- No HTTPS/TLS support
- CORS open to all origins

#### 6. **Single-User Architecture**
- No session management
- No user-specific query history
- No concurrent query optimization
- Single SQLite database (not suitable for concurrent writes)

#### 7. **Limited Database Support**
- SQLite only (not PostgreSQL, MySQL, etc.)
- No connection pooling
- No read replicas or failover
- No query optimization or indexing strategy
- In-memory knowledge base (lost on restart)

#### 8. **No Monitoring/Observability**
- No metrics export (Prometheus, Datadog)
- No distributed tracing
- No error tracking (Sentry, etc.)
- Basic logging only
- No alerting system

#### 9. **Performance Constraints**
- In-memory document store limited by RAM
- No caching layer (Redis, Memcached)
- Synchronous processing (no async DB queries)
- No pagination for large result sets
- No query timeout handling

#### 10. **UI Limitations**
- No result export (CSV, Excel, PDF)
- No query history or favorites
- No dark/light theme toggle
- No accessibility features (ARIA labels)
- No mobile app version
- No offline support

### 📊 Sample Data Details

```python
# Database Tables & Sample Data
DATABASE = {
    "products": {
        "count": 14,
        "categories": ["Electronics", "Accessories", "Furniture"],
        "example": ["MacBook Pro 16\"", "iPhone 15 Pro", "Office Chair"]
    },
    "customers": {
        "count": 10,
        "cities": ["New York", "Los Angeles", "Chicago", "Houston", "Phoenix"],
        "date_range": "2024-01-15 to 2024-05-01"
    },
    "sales": {
        "count": 200,
        "date_range": "Last 6 months",
        "total_revenue": "~$200,000 (simulated)"
    },
    "employees": {
        "count": 10,
        "departments": ["Engineering", "Design", "Marketing", "Sales", "HR"],
        "salary_range": "$55,000 - $120,000"
    }
}

# Knowledge Base Topics
KNOWLEDGE_BASE = [
    "Machine Learning", "SQL", "Python", "FastAPI",
    "Cloud Computing", "Data Analysis", "Cybersecurity",
    "Docker", "Git", "REST APIs", "Databases", "Agile"
]
```

---

## Production Roadmap

### 🎯 To Make This Production-Ready

#### Phase 1: Real Data Integration (Week 1-2)
- [ ] Replace SQLite with PostgreSQL/MySQL
- [ ] Connect to actual business databases
- [ ] Implement connection pooling (SQLAlchemy)
- [ ] Add database migration support (Alembic)
- [ ] Integrate real document sources (SharePoint, Confluence, Google Drive)

#### Phase 2: Intelligence Upgrade (Week 3-4)
- [ ] Integrate LLM for SQL generation (GPT-4, Claude)
- [ ] Implement vector embeddings (Sentence Transformers, OpenAI)
- [ ] Add ChromaDB/Pinecone for semantic search
- [ ] Train custom classification model
- [ ] Implement query intent detection

#### Phase 3: Production Infrastructure (Week 5-6)
- [ ] Add authentication (JWT, OAuth2)
- [ ] Implement rate limiting
- [ ] Add Redis caching layer
- [ ] Set up load balancing
- [ ] Configure HTTPS/TLS

#### Phase 4: Monitoring & DevOps (Week 7-8)
- [ ] Add Prometheus metrics
- [ ] Set up Grafana dashboards
- [ ] Implement error tracking (Sentry)
- [ ] Add CI/CD pipeline
- [ ] Docker Compose for multi-service

#### Phase 5: Advanced Features (Week 9-12)
- [ ] Multi-database support
- [ ] Query optimization suggestions
- [ ] Natural language query explanations
- [ ] Result visualization (charts, graphs)
- [ ] Export functionality (CSV, PDF, Excel)
- [ ] Email/slack notifications
- [ ] Audit logging

---

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👤 Author

**Surabhi Chandrakant**

- GitHub: [@surabhi-chandrakant](https://github.com/surabhi-chandrakant)
- Repository: [Intelligent-Query-Router](https://github.com/surabhi-chandrakant/Intelligent-Query-Router-.git)

---

## 🙏 Acknowledgments

- FastAPI for the amazing web framework
- SQLite for embedded database support
- The open-source community for inspiration

---

## 📞 Support

For support, please open an issue in the GitHub repository or contact the maintainer.

---

**⭐ Star this repository if you find it useful! ⭐**
```

Save this as `README.md` in your project root and push it to GitHub. This comprehensive README includes:

1. ✅ Clear project overview
2. ✅ Detailed architecture diagrams
3. ✅ Complete API documentation
4. ✅ Honest limitations section
5. ✅ Sample data documentation
6. ✅ Production roadmap
7. ✅ Installation instructions
8. ✅ Usage examples

The README is honest about the current state (sample data, simple algorithms) while showing the clear path to production readiness.
