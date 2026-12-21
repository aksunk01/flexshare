import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .migrate import run_migrations
from .routers import auth, balances, dev, listings, notifications, requests, restaurants, reviews, transactions

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    applied = run_migrations()
    if applied:
        logging.info("applied migrations: %s", applied)
    yield


app = FastAPI(title="FlexShare API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "app_env": settings.app_env}


app.include_router(auth.router)
app.include_router(balances.router)
app.include_router(listings.router)
app.include_router(requests.router)
app.include_router(transactions.router)
app.include_router(notifications.router)
app.include_router(reviews.router)
app.include_router(restaurants.router)
app.include_router(dev.router)
