# -*- coding: utf-8 -*-
"""
Created on Mon Dec 15 23:50:08 2025

@author: Harshdeep
"""

import pymongo
import logging
import pandas as pd
from datetime import datetime, timedelta
from email_notifier import EmailNotifier

class InventoryDB:
    def __init__(self):
        try:
            self.client = pymongo.MongoClient("mongodb://10.0.0.14:27017")
            self.db = self.client["Harshdeep_Personal"]
            logging.info("Server connected")

            # Collections (tables)
            self.Product = self.db["Product"]
            self.Transaction = self.db["Transaction"]
            self.User = self.db["User"]
            
            # Email notifier for low stock alerts
            self.email_notifier = EmailNotifier()
            
            # Track last email sent time per product to avoid spam
            # Format: {product_id: last_email_time}
            self.last_email_sent = {}
            self.email_cooldown_hours = 24  # Send email max once per 24 hours per product

        except pymongo.errors.ServerSelectionTimeoutError as err:
            logging.error(err)
            raise Exception("Database connection failed")

    # ---------------- ROLE ACCESS ----------------
    def has_access(self, user_role, action):
        role_permissions = {
            "admin": [
                "create_product",
                "update_product",
                "view_product",
                "add_transaction",
                "view_reports",
                "manage_users"
                ],
            
            "employee": ["view_product","add_transaction"] }
        return action in role_permissions.get(user_role, [])
    
    
    # ---------------- PRODUCT TABLE ----------------
    def create_product_table(self, df):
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
                "updatedat": row["Date"]})

        if product_docs:
            self.Product.insert_many(product_docs)
            logging.info("Product table created with real data")
            
            
    # ---------------- STOCK UPDATE METHOD ---------------- 
    def update_stock_after_sale(self, product_id, sold_qty):
        # Support both old and new field names for backward compatibility
        self.Product.update_one(
            {"_id": product_id},
            {
                "$inc": {"stockLevel": -sold_qty, "quantity": -sold_qty},
                "$set": {"updatedAt": datetime.now(), "updatedat": datetime.now()}
            }
        )
        
        # Check if product fell below threshold and send email
        self.check_and_send_low_stock_email(product_id)
        
    # ---------------- LOW STOCK ALERT ---------------- 
    def low_stock_alerts(self):
        alerts = self.check_low_stock_alerts()
        if alerts:
            for p in alerts:
                logging.warning(
                "LOW STOCK ALERT: %s | Available: %s",
                p["name"],
                p.get("stockLevel", p.get("quantity", 0))
            )
                print("LOW STOCK ALERT:", p["name"], p.get("stockLevel", p.get("quantity", 0)))
            
            # Send email notification if enabled
            self.email_notifier.send_low_stock_alert(alerts)
        else:
                logging.info("No low stock alerts")
                
    # ---------------- LOW STOCK CHECK ---------------- 
    def check_low_stock_alerts(self):
        # Get all products first, then filter in Python for better compatibility
        all_products = list(self.Product.find({}))
        
        # Filter products that are below threshold
        filtered_products = []
        for product in all_products:
            # Get stock level (support both old and new field names)
            stock_level = product.get("stockLevel")
            if stock_level is None:
                stock_level = product.get("quantity", 0)
            
            # Get min threshold (support both old and new field names)
            min_threshold = product.get("minStockThreshold")
            if min_threshold is None:
                min_threshold = product.get("minthreshold")
            if min_threshold is None:
                min_threshold = product.get("minThreshold", 0)
            
            # Convert to numbers to ensure proper comparison
            try:
                stock_level = float(stock_level) if stock_level is not None else 0
                min_threshold = float(min_threshold) if min_threshold is not None else 0
            except (ValueError, TypeError):
                stock_level = 0
                min_threshold = 0
            
            # Only include if stock level is less than or equal to threshold
            # Also include if stock is 0 (out of stock) regardless of threshold
            if stock_level <= min_threshold or stock_level == 0:
                filtered_products.append(product)
        
        return filtered_products
    
    # ---------------- AUTOMATIC LOW STOCK EMAIL CHECK ---------------- 
    def check_and_send_low_stock_email(self, product_id):
        """
        Check if a product fell below threshold and send email automatically
        This is called after stock updates to detect threshold breaches
        """
        try:
            product = self.Product.find_one({"_id": product_id})
            if not product:
                return
            
            # Get stock level and threshold
            stock_level = product.get("stockLevel")
            if stock_level is None:
                stock_level = product.get("quantity", 0)
            
            min_threshold = product.get("minStockThreshold")
            if min_threshold is None:
                min_threshold = product.get("minthreshold")
            if min_threshold is None:
                min_threshold = product.get("minThreshold", 0)
            
            # Convert to numbers
            try:
                stock_level = float(stock_level) if stock_level is not None else 0
                min_threshold = float(min_threshold) if min_threshold is not None else 0
            except (ValueError, TypeError):
                return
            
            # Check if product is below threshold
            if stock_level <= min_threshold:
                # Check cooldown to avoid spam (send max once per 24 hours per product)
                product_id_str = str(product_id)
                last_sent = self.last_email_sent.get(product_id_str)
                
                should_send = True
                if last_sent:
                    time_since_last = datetime.now() - last_sent
                    if time_since_last < timedelta(hours=self.email_cooldown_hours):
                        should_send = False
                        logging.info(f"Email cooldown active for product {product_id_str}, skipping email")
                
                if should_send:
                    # Send email for this product
                    self.email_notifier.send_low_stock_alert([product])
                    self.last_email_sent[product_id_str] = datetime.now()
                    logging.info(f"Automatic low stock email sent for product {product.get('name', 'Unknown')} (ID: {product_id_str})")
        except Exception as e:
            logging.error(f"Error checking low stock email for product {product_id}: {str(e)}")
    
    # ---------------- INVENTORY REPORT EXPORT ----------------
    def export_inventory_report(self):
        data = list(self.Product.find({}, {"_id": 0}))
        df = pd.DataFrame(data)
        df.to_csv("inventory_report.csv", index=False)
        logging.info("Inventory report exported successfully")
        return df

    # ---------------- USER TABLE ----------------
    def create_user(self):
        user_id = self.User.insert_one({
            "username": "admin1",
            "password":"admin123",
            "email": "admin1@gmail.com",
            "role": "admin",
            "createdat": datetime.now()
        }).inserted_id

        logging.info("User table created")
        return user_id

    # ---------------- TRANSACTION TABLE ----------------
    def create_transaction_table(self, df):
        product_map = {
            p["productCode"]: p["_id"]
            for p in self.Product.find({}, {"productCode": 1})}

        transaction_docs = []

        for _, row in df.iterrows():
            transaction_docs.append({
                "productid": product_map[row["Product ID"]],
                "invoiceid": row["Invoice ID"],
                "quantityChange": -int(row["Quantity sold"]),
                "salesamount": row["Sales"],
                "tax": row["Tax 5%"],
                "paymentmethod": row["Payment"],
                "branch": row["Branch"],
                "city": row["City"],
                "timestamp": pd.to_datetime(f"{row['Date']} {row['Time']}")})
            
            # UPDATE STOCK AFTER EACH SALE
            self.update_stock_after_sale(
                product_map[row["Product ID"]],
                int(row["Quantity sold"])
                )

        if transaction_docs:
            self.Transaction.insert_many(transaction_docs)
            logging.info("Transaction table created with real data")
