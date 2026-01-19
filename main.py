from fastapi import FastAPI
import logging
import pandas as pd
import datetime as dt
from base import InventoryDB

# ---------------- LOGGING ----------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

# ---------------- FASTAPI APP ----------------
app = FastAPI(title="Stock Inventory Backend")

# ---------------- INVENTORY CLASS ----------------
class Inventory:
    def __init__(self):
        # ⚠️ TEMP path (we will fix for cloud later)
        self.path = "SuperMarket Analysis.csv"
        logging.info("Inventory initialized")

    def load_data(self):
        df = pd.read_csv(self.path)
        logging.info("CSV loaded")
        return df

    def clean_data(self):
        df = self.load_data()

        df["Date"] = pd.to_datetime(df["Date"])
        df["Time"] = pd.to_datetime(df["Time"]).dt.time
        df["month"] = df["Date"].dt.month_name()
        df["year"] = df["Date"].dt.year

        df.drop_duplicates(inplace=True)
        df.columns = df.columns.str.strip()
        df["Branch"], df["City"] = df["City"], df["Branch"]

        if "gross margin percentage" in df.columns:
            if df["gross margin percentage"].nunique() == 1:
                df.drop(columns=["gross margin percentage"], inplace=True)

        df = df.rename(columns={
            "Product line": "Product name",
            "Quantity": "Quantity sold"
        })

        df["Product ID"] = "P" + (df.index + 1).astype(str)
        df["Product availability"] = (
            df.groupby("Product name")["Product name"].transform("count")
        )

        return df

# ---------------- ROUTES ----------------
@app.get("/")
def root():
    return {"message": "Backend is live 🚀"}

@app.post("/process-inventory")
def process_inventory():
    inventory = Inventory()
    df = inventory.clean_data()

    db = InventoryDB()
    db.export_inventory_report()
    db.low_stock_alerts()
    db.create_product_table(df)
    db.create_user()
    db.create_transaction_table(df)

    return {
        "status": "success",
        "rows_processed": len(df)
    }
