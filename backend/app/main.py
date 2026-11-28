from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.db import engine
from app.routers import (
    auth,
    cards,
    fixed_expenses,
    income,
    installments,
    payments,
    purchases,
    reports,
    export
)

app = FastAPI(title="Finance API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    auth, cards, purchases, installments, reports, payments, income, fixed_expenses, export
):
    app.include_router(module.router)


@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}