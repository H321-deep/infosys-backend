# -*- coding: utf-8 -*-
"""
Inventory Database Layer
MongoDB Atlas + Render Ready
"""

import os
import pymongo
import logging
import pandas as pd
from datetime import datetime, timedelta
from email_notifier import EmailNotifier


class InventoryDB:
    def __init__(self):
        try:
            # Read MongoDB URI from environment variable
            mongo_uri = os.getenv("MONGO_URI")

            if not mongo_uri:
                raise Exception("MONGO_URI environment variable not set")

            self.client = pymongo.MongoClient(
                mongo_uri,
                serverSelectionTimeoutMS=5000
            )

            # Database name
            self.db = self.client["Harshdeep_Personal"]

            logging.info("MongoDB connected successfully")

            # Collections
            self.Product = self.db["Product"]
            self.Transaction = self.db["Transaction"]
            self.User = self.db["User"]

            # Email notifier
            self.email_notifier = EmailNotifier()

            # Email cooldown
            self.last_email_sent = {}
            self.email_cooldown_hours = 24

        except Exception as err:
            logging.error(f"Database connection failed: {err}")
            # DO NOT crash app – let API still start
            self.client = None
            self.db = None
            self.Product = None
            self.Transaction = None
            self.User = None

    # ---------------- ROLE ACCESS ----------------
    def has_access(self, user_role, action):
        role_permissions = {
            "admin": [
                "create_product",
                "update_product",
                "view_product",
                "add_transaction",
                "view_reports",
                "manage_users",
            ],
            "employee": ["view_product", "add_transaction"],
        }
        return action in role_permissions.get(user_role, [])

    # ---------------- PRODUCT TABLE ----------------
    def create_product_table(self, df):
        if not self.Product:
            return

        product_docs = []

        for pid, grp in df.groupby("Product ID"):
            row = grp.iloc[0]
            product_docs.append({
                "productCode": pid,
                "name": row["Product name"],
                "price": row["Unit price"],
                "quantity": int(row["Product availability"]),
                "minthreshold": 20,
                "category": row["Product name"],
                "createdat": row["Date"],
                "updatedat": row["Date"],
            })

        if product_docs:
            self.Product.insert_many(product_docs)
            logging.info("Product table created")

    # ---------------- STOCK UPDATE ----------------
    def update_stock_after_sale(self, product_id, sold_qty):
        if not self.Product:
            return

        self.Product.update_one(
            {"_id": product_id},
            {
                "$inc": {"stockLevel": -sold_qty, "quantity": -sold_qty},
                "$set": {"updatedAt": datetime.now(), "updatedat": datetime.now()},
            },
        )

        self.check_and_send_low_stock_email(product_id)

    # ---------------- LOW STOCK CHECK ----------------
    def check_low_stock_alerts(self):
        if not self.Product:
            return []

        products = list(self.Product.find({}))
        alerts = []

        for product in products:
            stock = product.get("stockLevel", product.get("quantity", 0))
            threshold = product.get(
                "minStockThreshold",
                product.get("minthreshold", 0)
            )

            try:
                stock = float(stock)
                threshold = float(threshold)
            except Exception:
                continue

            if stock <= threshold:
                alerts.append(product)

        return alerts

    # ---------------- AUTO EMAIL ----------------
    def check_and_send_low_stock_email(self, product_id):
        if not self.Product:
            return

        product = self.Product.find_one({"_id": product_id})
        if not product:
            return

        stock = product.get("stockLevel", product.get("quantity", 0))
        threshold = product.get(
            "minStockThreshold",
            product.get("minthreshold", 0)
        )

        try:
            stock = float(stock)
            threshold = float(threshold)
        except Exception:
            return

        if stock > threshold:
            return

        pid = str(product_id)
        last_sent = self.last_email_sent.get(pid)

        if last_sent and datetime.now() - last_sent < timedelta(hours=self.email_cooldown_hours):
            return

        self.email_notifier.send_low_stock_alert([product])
        self.last_email_sent[pid] = datetime.now()

    # ---------------- EXPORT ----------------
    def export_inventory_report(self):
        if not self.Product:
            return pd.DataFrame()

        data = list(self.Product.find({}, {"_id": 0}))
        df = pd.DataFrame(data)
        df.to_csv("inventory_report.csv", index=False)
        return df

    # ---------------- USER ----------------
    def create_user(self):
        if not self.User:
            return None

        return self.User.insert_one({
            "username": "admin1",
            "password": "admin123",
            "email": "admin1@gmail.com",
            "role": "admin",
            "createdat": datetime.now(),
        }).inserted_id

    # ---------------- TRANSACTION ----------------
    def create_transaction_table(self, df):
        if not self.Product or not self.Transaction:
            return

        product_map = {
            p["productCode"]: p["_id"]
            for p in self.Product.find({}, {"productCode": 1})
        }

        transactions = []

        for _, row in df.iterrows():
            transactions.append({
                "productid": product_map[row["Product ID"]],
                "invoiceid": row["Invoice ID"],
                "quantityChange": -int(row["Quantity sold"]),
                "salesamount": row["Sales"],
                "tax": row["Tax 5%"],
                "paymentmethod": row["Payment"],
                "branch": row["Branch"],
                "city": row["City"],
                "timestamp": pd.to_datetime(
                    f"{row['Date']} {row['Time']}"
                ),
            })

            self.update_stock_after_sale(
                product_map[row["Product ID"]],
                int(row["Quantity sold"]),
            )

        if transactions:
            self.Transaction.insert_many(transactions)
