# -*- coding: utf-8 -*-
"""
Created on Tue Dec  2 17:00:08 2025

@author: Harshdeep
"""

import pandas as pd
import numpy as np 

file =r"C:/Users/Harshdeep/Pictures/Infosys_Internship/SuperMarket Analysis.csv"
df = pd.read_csv(file)
print(df.columns.tolist())
    
# For Cleaning the data set 
df.info()

#Convert date to datetime
df['Date'] = pd.to_datetime(df['Date'])
df['Time'] = pd.to_datetime(df['Time']).dt.time
df["month"] = df["Date"].dt.month_name()
df["year"] = df["Date"].dt.year
# Remove Duplicates
df.drop_duplicates(inplace=True)

#Strip spaces from column names
df.columns = df.columns.str.strip()

#Check categorical columns for inconsistent values
for col in ['Branch','City','Customer type','Gender','Product line','Payment']:
    print(df[col].unique())

#Correct the city and branch name 
df['Branch'], df['City'] = df['City'], df['Branch']
# print(df['Branch'].unique())
# print(df['City'].unique())
    
#Validate numeric columns (no negatives, wrong values)    
df.describe()

#Drop gross margin percentage if it’s constant (usually 4.761905%)
if df['gross margin percentage'].nunique() == 1:
    df.drop(columns=['gross margin percentage'], inplace=True)

#Chceking the missing values
df.isnull().sum()

# Creating the nessarry columns that's needed
df = df.rename(columns={'Product line':'Product name'})
df = df.rename(columns={'Quantity':'Quantity sold'})
df['Product ID'] = 'P' + (df.index + 1).astype(str)
df['Product availability'] = df.groupby('Product name')['Product name'].transform('count')
print(df.columns.tolist())

# Rearrange the column name 
df = df[['Date','Product ID','Product name','Product availability','Invoice ID','Branch','City','Customer type','Gender','Unit price','Quantity sold','Tax 5%','Sales','Time','Payment','cogs','gross income','Rating','month','year']]

finnal_df = df
# df.to_csv("C:/Users/Harshdeep/Pictures/Infosys_Internship/finnal_output.csv", index=False)



# Creating the DB tables:-
import pymongo
import logging
from datetime import datetime

def DBConnection():
    try:
        client = pymongo.MongoClient("mongodb://10.0.0.14:27017")
        db = client["Harshdeep_Personal"]
        logging.info("Server connected")
        return db
    except pymongo.errors.ServerSelectionTimeoutError as err:
        logging.error(err)
        return None

# Get DB object
db = DBConnection()

# Creating the product table 
product_docs = []

for pid, grp in finnal_df.groupby("Product ID"):
    row = grp.iloc[0]

    product_docs.append({
        "productCode": pid,
        "name": row["Product name"],
        "price": row["Unit price"],
        "quantity": int(row["Product availability"]),
        "category": row["Product name"],
        "createdAt": row["Date"],
        "updatedAt": row["Date"]
    })

db.Product.insert_many(product_docs)
print("Product table created with real data")


# Create Product Mapping (IMPORTANT STEP)
product_map = {p["productCode"]: p["_id"]
    for p in db.Product.find({}, {"productCode": 1})}

# User Table
user_id = db.User.insert_one({
    "username": "admin1",
    "email": "admin1@gmail.com",
    "role": "admin",
    "createdAt": datetime.now()}).inserted_id
print("User table created")

# Transaction Table
transaction_docs = []

for _, row in finnal_df.iterrows():
    transaction_docs.append({
        "productId": product_map[row["Product ID"]],
        "invoiceId": row["Invoice ID"],
        "quantityChange": -int(row["Quantity sold"]),
        "salesAmount": row["Sales"],
        "tax": row["Tax 5%"],
        "paymentMethod": row["Payment"],
        "branch": row["Branch"],
        "city": row["City"],
        "timestamp": pd.to_datetime(f"{row['Date']} {row['Time']}")
    })

db.Transaction.insert_many(transaction_docs)
print("Transaction table created with real data")
