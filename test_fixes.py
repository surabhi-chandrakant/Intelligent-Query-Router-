import requests
import json

BASE_URL = "http://localhost:8000"

tests = [
    {
        "name": "Blockchain returns no documents",
        "query": "What is Blockchain?",
        "checks": [
            ("Returns 0 documents", lambda d: d.get('text_result', {}).get('total_documents', 99) == 0),
            ("Low confidence", lambda d: d['confidence_score'] <= 0.5),
        ]
    },
    {
        "name": "Customer count returns COUNT",
        "query": "customer count",
        "checks": [
            ("Classified as SQL", lambda d: d['query_type'] == 'sql'),
            ("Returns count not list", lambda d: 'total_customers' in str(d.get('sql_result', {}).get('results', []))),
            ("Only 1 row", lambda d: d.get('sql_result', {}).get('row_count', 0) == 1),
        ]
    },
    {
        "name": "Employees in creation order",
        "query": "Show employees in creation order",
        "checks": [
            ("Classified as SQL", lambda d: d['query_type'] == 'sql'),
            ("Ordered by ID", lambda d: 'ORDER BY id' in d.get('sql_result', {}).get('sql_query', '')),
        ]
    },
    {
        "name": "Filter electronics",
        "query": "Filter electronics products",
        "checks": [
            ("Classified as SQL", lambda d: d['query_type'] == 'sql'),
            ("Has WHERE clause", lambda d: 'WHERE' in d.get('sql_result', {}).get('sql_query', '')),
        ]
    },
    {
        "name": "Python returns correct doc",
        "query": "What is Python?",
        "checks": [
            ("Has documents", lambda d: d.get('text_result', {}).get('total_documents', 0) > 0),
            ("Python doc first", lambda d: 'python' in d.get('text_result', {}).get('documents', [{}])[0].get('title', '').lower()),
        ]
    },
    {
        "name": "Products → SQL",
        "query": "Show all products",
        "checks": [
            ("Classified as SQL", lambda d: d['query_type'] == 'sql'),
            ("14 products", lambda d: d.get('sql_result', {}).get('row_count', 0) == 14),
        ]
    },
    {
        "name": "Special chars validation",
        "query": "{}",
        "checks": [
            ("Confidence 0", lambda d: d['confidence_score'] == 0.0),
            ("Validation message", lambda d: 'invalid' in str(d.get('text_result', {}).get('documents', [])).lower()),
        ]
    },
    {
        "name": "JOIN query works",
        "query": "Who bought products",
        "checks": [
            ("Classified as SQL", lambda d: d['query_type'] == 'sql'),
            ("Has JOIN", lambda d: 'JOIN' in d.get('sql_result', {}).get('sql_query', '')),
        ]
    },
    {
        "name": "Top products with data",
        "query": "Show me top selling products",
        "checks": [
            ("Classified as SQL", lambda d: d['query_type'] == 'sql'),
            ("Has results", lambda d: d.get('sql_result', {}).get('row_count', 0) > 0),
            ("Has product names", lambda d: 'product_name' in str(d.get('sql_result', {}).get('results', [{}])[0])),
        ]
    },
    {
        "name": "Empty query rejected",
        "query": "",
        "checks": [
            ("Confidence 0", lambda d: d['confidence_score'] == 0.0),
        ]
    },
]

print("🧪 RUNNING ALL VERIFICATION TESTS\n")

# Check server
try:
    r = requests.get(f"{BASE_URL}/health", timeout=5)
    print(f"✅ Server: {r.json()['status']} (v{r.json().get('version', '?')})")
except:
    print("❌ Server not running! Start: python web_app.py")
    exit(1)

passed = 0
failed = 0

for test in tests:
    print(f"\n{'='*50}")
    print(f"🧪 {test['name']}")
    print(f"📝 Query: {test['query']}")
    
    try:
        r = requests.post(f"{BASE_URL}/query", json={"query": test['query']}, timeout=10)
        data = r.json()
        
        print(f"   Type: {data.get('query_type')} | Confidence: {data.get('confidence_score')}")
        
        test_passed = True
        for check_name, check_fn in test['checks']:
            try:
                result = check_fn(data)
                print(f"   {'✅' if result else '❌'} {check_name}")
                if not result:
                    test_passed = False
            except Exception as e:
                print(f"   ❌ {check_name} - Error: {e}")
                test_passed = False
        
        if test_passed:
            passed += 1
        else:
            failed += 1
            
    except Exception as e:
        print(f"   ❌ Request failed: {e}")
        failed += 1

print(f"\n{'='*50}")
print(f"📊 RESULTS: {passed}/{passed+failed} passed")
if failed == 0:
    print("🎉 ALL TESTS PASSED!")
else:
    print(f"⚠️ {failed} test(s) failed")