from fastapi import FastAPI
from sqlalchemy import text

from app.db import engine
from app.routers import cards, installments, payments, purchases, reports


app = FastAPI(title="Finance API")

app.include_router(cards.router)
app.include_router(installments.router)
app.include_router(payments.router)
app.include_router(purchases.router)
app.include_router(reports.router)

@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}