from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
app = FastAPI(title = "Kopeyka AI API")

app.add_middleware(         #allow reguests from React dev server
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

transactions = [    #testing data for transactions
    
    {
        "id": 1,
        "title": "Groceries",
        "amount": 25.50,
        "category": "Food",
        "type": "expense",
    },
    {
        "id": 2,
        "title": "Salary",
        "amount": 1200.00,
        "category": "Income",
        "type": "income",
    },
]

@app.get("/")
def home():
    return {
        "message": "Kopeyka AI API is running!"
    }


@app.get("/transactions")
def get_transactions():
    return transactions


@app.post("/transactions")
def add_transaction(transaction: dict):
    transaction["id"] = max(
        (item["id"] for item in transactions),
        default=0,
    ) + 1

    transactions.append(transaction)

    return {
        "message": "Transaction added successfully",
        "transaction": transaction,
    }



