# -*- coding: utf-8 -*-
"""
Created on Mon Dec 15 23:50:49 2025

@author: Harshdeep
"""

import pandas as pd 
import numpy as np 
import logging 
import datetime as dt
from base import InventoryDB



LOG_FILENAME = 'C://CSCSPV/BANK/LOG/inventory stock' + str(dt.datetime.now().date()) + '.log'
logformat = '%(asctime)s %(levelname)s %(name)s %(process)d:%(message)s'
logging.basicConfig(filename=LOG_FILENAME, format=logformat, level=logging.INFO)

class Inventory:
     def __init__(self):
         self.path = r"C:/Users/Harshdeep/Pictures/Infosys_Internship/SuperMarket Analysis.csv"
         logging.info("Inventory initialized")
         
     def load_data(self):
         try:
             df = pd.read_csv(self.path)
             logging.info("csv file loaded successfully")
             return df
         except Exception as err:
               logging.info("Error loadind CSV: %s", err)
    
     def clean_data(self):
         df = self.load_data()
         logging.info("Data cleaning Started")
         
         # Convert date & time 
         df["Date"] = pd.to_datetime(df["Date"])
         df["Time"] = pd.to_datetime(df["Time"]).dt.time
         df["month"] = df["Date"].dt.month_name()
         df["year"] = df["Date"].dt.year
         
         # Remove duplicates
         df.drop_duplicates(inplace=True)
         
         # Strip spaces from columns
         df.columns = df.columns.str.strip()
         
         # Swap Branch & City
         df["Branch"], df["City"] = df["City"], df["Branch"]
         
         # Drop constant column
         if "gross margin percentage" in df.columns:
             if df["gross margin percentage"].nunique() == 1:
                 df.drop(columns=["gross margin percentage"], inplace=True)
         
         # Rename columns
         df = df.rename(columns={
            "Product line": "Product name",
            "Quantity": "Quantity sold"})
         
         # Create required columns
         df["Product ID"] = "P" + (df.index + 1).astype(str)
         df["Product availability"] = (df.groupby("Product name")["Product name"].transform("count"))
         
         # Reorder columns
         df = df[["Date","Product ID","Product name","Product availability",
                "Invoice ID","Branch","City","Customer type","Gender",
                "Unit price","Quantity sold","Tax 5%","Sales","Time",
                "Payment","cogs","gross income","Rating","month","year"]]
         
         logging.info("Data cleaning completed")
         return df
     
if __name__ == "__main__":
    inventory = Inventory()
    final_df = inventory.clean_data()
    db = InventoryDB()
    db.export_inventory_report()

    db.low_stock_alerts()
    db.create_product_table(final_df)
    db.create_user()
    db.create_transaction_table(final_df)
    print("Final dataframe ready")        