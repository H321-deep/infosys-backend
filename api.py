# -*- coding: utf-8 -*-
import bcrypt
import jwt
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Literal
from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from base import InventoryDB

# ======================================================
# APP INIT
# ======================================================

app = FastAPI(
    title="Smart Inventory Management System",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://h321-deep.github.io",
        "http://localhost:4200"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

db = InventoryDB()

# JWT Configuration
SECRET_KEY = "your-secret-key-change-in-production"  # Change this in production!
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24

security = HTTPBearer()

# ======================================================
# UTILS
# ======================================================

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

def get_current_user(token_data: dict = Depends(verify_token)):
    username = token_data.get("sub")
    user = db.User.find_one({"username": username})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

# ======================================================
# MODELS
# ======================================================

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserCreate(BaseModel):
    username: str = Field(..., min_length=1)
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: Literal["admin", "user"]


class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(None, min_length=6)
    role: Optional[Literal["admin", "user"]] = None


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    supplier: Optional[str] = None
    unitPrice: float = Field(default=0, ge=0)
    minStockThreshold: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    sku: Optional[str] = Field(None, min_length=1)
    name: Optional[str] = Field(None, min_length=1)
    category: Optional[str] = Field(None, min_length=1)
    supplier: Optional[str] = None
    unitPrice: Optional[float] = Field(None, ge=0)
    minStockThreshold: Optional[int] = Field(None, ge=0)


class StockUpdate(BaseModel):
    quantity: int = Field(..., gt=0)
    type: Literal["in", "out"]
    notes: Optional[str] = None


class TransactionCreate(BaseModel):
    productId: str = Field(..., min_length=1)
    type: Literal["purchase", "sale"]
    quantity: int = Field(..., gt=0)
    unitPrice: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None


class ErrorResponse(BaseModel):
    error: str
    message: str
    statusCode: int

# ======================================================
# AUTHENTICATION APIs
# ======================================================

@app.post("/login")
def login(data: LoginRequest):
    user = db.User.find_one({"email": data.email})
    if not user:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Invalid credentials",
                "message": "Email or password is incorrect",
                "statusCode": 401
            }
        )

    if not verify_password(data.password, user["password"]):
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Invalid credentials",
                "message": "Email or password is incorrect",
                "statusCode": 401
            }
        )

    access_token = create_access_token(data={"sub": user["username"], "role": user["role"]})
    
    return {
        "username": user["username"],
        "email": user["email"],
        "role": user["role"],
        "message": "Login successful",
        "token": access_token
    }

# ======================================================
# USER MANAGEMENT APIs
# ======================================================

@app.post("/users")
def create_user(user: UserCreate, current_user: dict = Depends(get_current_user)):
    # Check if user is admin
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can create users",
                "statusCode": 403
            }
        )

    if db.User.find_one({"username": user.username}):
        raise HTTPException(
            status_code=409,
            detail={
                "error": "User already exists",
                "message": f"Username '{user.username}' is already taken",
                "statusCode": 409
            }
        )

    if db.User.find_one({"email": user.email}):
        raise HTTPException(
            status_code=409,
            detail={
                "error": "Email already exists",
                "message": f"Email '{user.email}' is already registered",
                "statusCode": 409
            }
        )

    user_id = db.User.insert_one({
        "username": user.username,
        "email": user.email,
        "password": hash_password(user.password),
        "role": user.role,
        "createdat": datetime.now()
    }).inserted_id

    return {
        "id": str(user_id),
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "message": "User created successfully"
    }


@app.get("/users")
def list_users(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can view all users",
                "statusCode": 403
            }
        )
    users = list(db.User.find({}, {"password": 0}))
    for user in users:
        user["id"] = str(user["_id"])
        del user["_id"]
    return users


@app.put("/users/{username}")
def update_user(username: str, user: UserUpdate, current_user: dict = Depends(get_current_user)):
    # Users can only update themselves, unless they're admin
    if current_user["role"] != "admin" and current_user["username"] != username:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "You can only update your own profile",
                "statusCode": 403
            }
        )

    existing_user = db.User.find_one({"username": username})
    if not existing_user:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "User not found",
                "message": f"User '{username}' does not exist",
                "statusCode": 404
            }
        )

    update_data = {}
    if user.username:
        if db.User.find_one({"username": user.username, "_id": {"$ne": existing_user["_id"]}}):
            raise HTTPException(
                status_code=409,
                detail={
                    "error": "Username already exists",
                    "message": f"Username '{user.username}' is already taken",
                    "statusCode": 409
                }
            )
        update_data["username"] = user.username
    if user.email:
        if db.User.find_one({"email": user.email, "_id": {"$ne": existing_user["_id"]}}):
            raise HTTPException(
                status_code=409,
                detail={
                    "error": "Email already exists",
                    "message": f"Email '{user.email}' is already registered",
                    "statusCode": 409
                }
            )
        update_data["email"] = user.email
    if user.password:
        update_data["password"] = hash_password(user.password)
    if user.role:
        if current_user["role"] != "admin":
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "Forbidden",
                    "message": "Only admins can change roles",
                    "statusCode": 403
                }
            )
        update_data["role"] = user.role

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Bad Request",
                "message": "No fields to update",
                "statusCode": 400
            }
        )

    update_data["updatedat"] = datetime.now()
    result = db.User.update_one(
        {"username": username},
        {"$set": update_data}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "User not found",
                "message": f"User '{username}' does not exist",
                "statusCode": 404
            }
        )

    updated_user = db.User.find_one({"username": update_data.get("username", username)}, {"password": 0})
    return {
        "id": str(updated_user["_id"]),
        "username": updated_user["username"],
        "email": updated_user["email"],
        "role": updated_user["role"],
        "message": "User updated successfully"
    }


@app.delete("/users/{username}")
def delete_user(username: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can delete users",
                "statusCode": 403
            }
        )

    result = db.User.delete_one({"username": username})

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "User not found",
                "message": f"User '{username}' does not exist",
                "statusCode": 404
            }
        )

    return {"message": "User deleted successfully"}

# ======================================================
# PRODUCT MANAGEMENT APIs
# ======================================================

@app.get("/products")
def get_products(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    lowStock: Optional[bool] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    query = {}
    
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"sku": {"$regex": search, "$options": "i"}},
            {"category": {"$regex": search, "$options": "i"}},
            {"supplier": {"$regex": search, "$options": "i"}}
        ]
    
    if category:
        query["category"] = category
    
    if lowStock:
        query["$expr"] = {"$lte": ["$stockLevel", "$minStockThreshold"]}
    
    products = list(db.Product.find(query))
    result = []
    for product in products:
        result.append({
            "id": str(product["_id"]),
            "sku": product.get("sku", product.get("productCode", "")),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "supplier": product.get("supplier", ""),
            "unitPrice": product.get("unitPrice", product.get("price", 0)),
            "stockLevel": product.get("stockLevel", product.get("quantity", 0)),
            "minStockThreshold": product.get("minStockThreshold", product.get("minthreshold", 0)),
            "createdAt": product.get("createdAt", product.get("createdat", datetime.now())).isoformat() if isinstance(product.get("createdAt", product.get("createdat")), datetime) else str(product.get("createdAt", product.get("createdat", datetime.now()))),
            "updatedAt": product.get("updatedAt", product.get("updatedat", datetime.now())).isoformat() if isinstance(product.get("updatedAt", product.get("updatedat")), datetime) else str(product.get("updatedAt", product.get("updatedat", datetime.now())))
        })
    return result


@app.get("/products/{id}")
def get_product_by_id(id: str, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        product = db.Product.find_one({"_id": ObjectId(id)})
    except:
        product = None
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Product not found",
                "message": f"Product with ID '{id}' does not exist",
                "statusCode": 404
            }
        )
    
    return {
        "id": str(product["_id"]),
        "sku": product.get("sku", product.get("productCode", "")),
        "name": product.get("name", ""),
        "category": product.get("category", ""),
        "supplier": product.get("supplier", ""),
        "unitPrice": product.get("unitPrice", product.get("price", 0)),
        "stockLevel": product.get("stockLevel", product.get("quantity", 0)),
        "minStockThreshold": product.get("minStockThreshold", product.get("minthreshold", 0)),
        "createdAt": product.get("createdAt", product.get("createdat", datetime.now())).isoformat() if isinstance(product.get("createdAt", product.get("createdat")), datetime) else str(product.get("createdAt", product.get("createdat", datetime.now()))),
        "updatedAt": product.get("updatedAt", product.get("updatedat", datetime.now())).isoformat() if isinstance(product.get("updatedAt", product.get("updatedat")), datetime) else str(product.get("updatedAt", product.get("updatedat", datetime.now())))
    }


@app.get("/products/sku/{sku}")
def get_product_by_sku(sku: str, current_user: dict = Depends(get_current_user)):
    product = db.Product.find_one({"$or": [{"sku": sku}, {"productCode": sku}]})
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Product not found",
                "message": f"Product with SKU '{sku}' does not exist",
                "statusCode": 404
            }
        )
    
    return {
        "id": str(product["_id"]),
        "sku": product.get("sku", product.get("productCode", "")),
        "name": product.get("name", ""),
        "category": product.get("category", ""),
        "supplier": product.get("supplier", ""),
        "unitPrice": product.get("unitPrice", product.get("price", 0)),
        "stockLevel": product.get("stockLevel", product.get("quantity", 0)),
        "minStockThreshold": product.get("minStockThreshold", product.get("minthreshold", 0)),
        "createdAt": product.get("createdAt", product.get("createdat", datetime.now())).isoformat() if isinstance(product.get("createdAt", product.get("createdat")), datetime) else str(product.get("createdAt", product.get("createdat", datetime.now()))),
        "updatedAt": product.get("updatedAt", product.get("updatedat", datetime.now())).isoformat() if isinstance(product.get("updatedAt", product.get("updatedat")), datetime) else str(product.get("updatedAt", product.get("updatedat", datetime.now())))
    }


@app.post("/products")
def create_product(product: ProductCreate, current_user: dict = Depends(get_current_user)):
    if db.Product.find_one({"$or": [{"sku": product.sku}, {"productCode": product.sku}]}):
        raise HTTPException(
            status_code=409,
            detail={
                "error": "Product already exists",
                "message": f"Product with SKU '{product.sku}' already exists",
                "statusCode": 409
            }
        )

    product_id = db.Product.insert_one({
        "sku": product.sku,
        "name": product.name,
        "category": product.category,
        "supplier": product.supplier,
        "unitPrice": product.unitPrice,
        "stockLevel": 0,
        "minStockThreshold": product.minStockThreshold,
        "createdAt": datetime.now(),
        "updatedAt": datetime.now()
    }).inserted_id

    created_product = db.Product.find_one({"_id": product_id})
    return {
        "id": str(product_id),
        "sku": created_product["sku"],
        "name": created_product["name"],
        "category": created_product["category"],
        "supplier": created_product.get("supplier", ""),
        "unitPrice": created_product["unitPrice"],
        "stockLevel": created_product["stockLevel"],
        "minStockThreshold": created_product["minStockThreshold"],
        "createdAt": created_product["createdAt"].isoformat(),
        "updatedAt": created_product["updatedAt"].isoformat(),
        "message": "Product created successfully"
    }


@app.put("/products/{id}")
def update_product(id: str, product: ProductUpdate, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        existing_product = db.Product.find_one({"_id": ObjectId(id)})
    except:
        existing_product = None
    
    if not existing_product:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Product not found",
                "message": f"Product with ID '{id}' does not exist",
                "statusCode": 404
            }
        )

    update_data = {}
    if product.sku:
        if db.Product.find_one({"$or": [{"sku": product.sku}, {"productCode": product.sku}], "_id": {"$ne": existing_product["_id"]}}):
            raise HTTPException(
                status_code=409,
                detail={
                    "error": "SKU already exists",
                    "message": f"SKU '{product.sku}' is already in use",
                    "statusCode": 409
                }
            )
        update_data["sku"] = product.sku
    if product.name:
        update_data["name"] = product.name
    if product.category:
        update_data["category"] = product.category
    if product.supplier is not None:
        update_data["supplier"] = product.supplier
    if product.unitPrice is not None:
        update_data["unitPrice"] = product.unitPrice
    if product.minStockThreshold is not None:
        update_data["minStockThreshold"] = product.minStockThreshold

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Bad Request",
                "message": "No fields to update",
                "statusCode": 400
            }
        )

    update_data["updatedAt"] = datetime.now()
    db.Product.update_one({"_id": existing_product["_id"]}, {"$set": update_data})

    updated_product = db.Product.find_one({"_id": existing_product["_id"]})
    return {
        "id": str(updated_product["_id"]),
        "sku": updated_product.get("sku", updated_product.get("productCode", "")),
        "name": updated_product["name"],
        "category": updated_product["category"],
        "supplier": updated_product.get("supplier", ""),
        "unitPrice": updated_product.get("unitPrice", updated_product.get("price", 0)),
        "stockLevel": updated_product.get("stockLevel", updated_product.get("quantity", 0)),
        "minStockThreshold": updated_product.get("minStockThreshold", updated_product.get("minthreshold", 0)),
        "createdAt": updated_product.get("createdAt", updated_product.get("createdat", datetime.now())).isoformat() if isinstance(updated_product.get("createdAt", updated_product.get("createdat")), datetime) else str(updated_product.get("createdAt", updated_product.get("createdat", datetime.now()))),
        "updatedAt": updated_product["updatedAt"].isoformat(),
        "message": "Product updated successfully"
    }


@app.delete("/products/{id}")
def delete_product(id: str, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        result = db.Product.delete_one({"_id": ObjectId(id)})
    except:
        result = type('obj', (object,), {'deleted_count': 0})()

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Product not found",
                "message": f"Product with ID '{id}' does not exist",
                "statusCode": 404
            }
        )

    return {"message": "Product deleted successfully"}


@app.post("/products/{id}/stock")
def update_stock_level(id: str, stock_update: StockUpdate, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        product = db.Product.find_one({"_id": ObjectId(id)})
    except:
        product = None
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Product not found",
                "message": f"Product with ID '{id}' does not exist",
                "statusCode": 404
            }
        )

    current_stock = product.get("stockLevel", product.get("quantity", 0))
    
    if stock_update.type == "in":
        new_stock = current_stock + stock_update.quantity
        transaction_type = "purchase"
        quantity_change = stock_update.quantity
    else:  # out
        if current_stock < stock_update.quantity:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Insufficient stock",
                    "message": f"Insufficient stock. Available: {current_stock}, Requested: {stock_update.quantity}",
                    "statusCode": 400
                }
            )
        new_stock = current_stock - stock_update.quantity
        transaction_type = "sale"
        quantity_change = -stock_update.quantity

    # Update stock
    db.Product.update_one(
        {"_id": product["_id"]},
        {
            "$set": {
                "stockLevel": new_stock,
                "updatedAt": datetime.now()
            }
        }
    )

    # Create transaction record
    unit_price = product.get("unitPrice", product.get("price", 0))
    db.Transaction.insert_one({
        "productId": product["_id"],
        "type": transaction_type,
        "quantity": abs(stock_update.quantity),
        "quantityChange": quantity_change,
        "unitPrice": unit_price,
        "totalAmount": unit_price * abs(stock_update.quantity),
        "userId": current_user["_id"],
        "userName": current_user["username"],
        "date": datetime.now(),
        "notes": stock_update.notes
    })

    # Check if product fell below threshold and send email automatically
    db.check_and_send_low_stock_email(product["_id"])

    return {
        "id": str(product["_id"]),
        "stockLevel": new_stock,
        "message": "Stock updated successfully"
    }


@app.get("/products/low-stock")
def get_low_stock_products(current_user: dict = Depends(get_current_user)):
    products = list(db.Product.find({
        "$expr": {"$lte": ["$stockLevel", "$minStockThreshold"]}
    }))
    
    result = []
    for product in products:
        result.append({
            "id": str(product["_id"]),
            "sku": product.get("sku", product.get("productCode", "")),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "supplier": product.get("supplier", ""),
            "unitPrice": product.get("unitPrice", product.get("price", 0)),
            "stockLevel": product.get("stockLevel", product.get("quantity", 0)),
            "minStockThreshold": product.get("minStockThreshold", product.get("minthreshold", 0)),
            "createdAt": product.get("createdAt", product.get("createdat", datetime.now())).isoformat() if isinstance(product.get("createdAt", product.get("createdat")), datetime) else str(product.get("createdAt", product.get("createdat", datetime.now()))),
            "updatedAt": product.get("updatedAt", product.get("updatedat", datetime.now())).isoformat() if isinstance(product.get("updatedAt", product.get("updatedat")), datetime) else str(product.get("updatedAt", product.get("updatedat", datetime.now())))
        })
    return result

# ======================================================
# TRANSACTION APIs
# ======================================================

@app.get("/transactions")
def get_transactions(
    type: Optional[str] = Query(None, pattern="^(purchase|sale|all)$"),
    startDate: Optional[str] = Query(None),
    endDate: Optional[str] = Query(None),
    productId: Optional[str] = Query(None),
    userId: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    query = {}
    
    if type and type != "all":
        query["type"] = type
    
    if startDate or endDate:
        date_query = {}
        if startDate:
            try:
                date_query["$gte"] = datetime.fromisoformat(startDate.replace("Z", "+00:00"))
            except:
                date_query["$gte"] = datetime.fromisoformat(startDate)
        if endDate:
            try:
                date_query["$lte"] = datetime.fromisoformat(endDate.replace("Z", "+00:00"))
            except:
                date_query["$lte"] = datetime.fromisoformat(endDate)
        query["date"] = date_query
    
    if productId:
        try:
            from bson import ObjectId
            query["productId"] = ObjectId(productId)
        except:
            pass
    
    if userId:
        try:
            from bson import ObjectId
            query["userId"] = ObjectId(userId)
        except:
            pass
    
    # Sort by date or timestamp, handle missing fields gracefully
    try:
        transactions = list(db.Transaction.find(query).sort([("date", -1), ("timestamp", -1)]))
    except:
        # Fallback if sorting fails
        transactions = list(db.Transaction.find(query))
    
    # Get product and user info for each transaction
    result = []
    for trans in transactions:
        try:
            # Handle missing productId gracefully
            product_id = trans.get("productId") or trans.get("productid")
            if not product_id:
                # Skip transactions without productId
                continue
            
            product = db.Product.find_one({"_id": product_id})
            user_id = trans.get("userId") or trans.get("userid")
            user = db.User.find_one({"_id": user_id}) if user_id else None
            
            # Apply search filter if provided
            if search:
                search_lower = search.lower()
                product_name = product.get("name", "").lower() if product else ""
                product_sku = product.get("sku", product.get("productCode", "")).lower() if product else ""
                user_name = user.get("username", "").lower() if user else ""
                if search_lower not in product_name and search_lower not in product_sku and search_lower not in user_name:
                    continue
            
            # Get date field (support both date and timestamp)
            trans_date = trans.get("date") or trans.get("timestamp")
            if isinstance(trans_date, datetime):
                date_str = trans_date.isoformat()
            elif trans_date:
                date_str = str(trans_date)
            else:
                date_str = datetime.now().isoformat()
            
            result.append({
                "id": str(trans["_id"]),
                "productId": str(product_id),
                "productName": product.get("name", "") if product else "",
                "productSku": product.get("sku", product.get("productCode", "")) if product else "",
                "type": trans.get("type", "sale" if trans.get("quantityChange", trans.get("quantitychange", 0)) < 0 else "purchase"),
                "quantity": abs(trans.get("quantity", abs(trans.get("quantityChange", trans.get("quantitychange", 0))))),
                "unitPrice": trans.get("unitPrice", trans.get("unitprice", product.get("unitPrice", product.get("price", 0)) if product else 0)),
                "totalAmount": trans.get("totalAmount", trans.get("totalamount", trans.get("salesamount", trans.get("salesAmount", 0)))),
                "userId": str(user_id) if user_id else "",
                "userName": user.get("username", "") if user else "",
                "date": date_str,
                "notes": trans.get("notes", "")
            })
        except Exception as e:
            # Log error but continue processing other transactions
            logging.error(f"Error processing transaction {trans.get('_id')}: {str(e)}")
            continue
    
    return result


@app.get("/transactions/{id}")
def get_transaction_by_id(id: str, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        trans = db.Transaction.find_one({"_id": ObjectId(id)})
    except:
        trans = None
    
    if not trans:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Transaction not found",
                "message": f"Transaction with ID '{id}' does not exist",
                "statusCode": 404
            }
        )
    
    product = db.Product.find_one({"_id": trans["productId"]})
    user = db.User.find_one({"_id": trans.get("userId")}) if trans.get("userId") else None
    
    return {
        "id": str(trans["_id"]),
        "productId": str(trans["productId"]),
        "productName": product.get("name", "") if product else "",
        "productSku": product.get("sku", product.get("productCode", "")) if product else "",
        "type": trans.get("type", "sale" if trans.get("quantityChange", 0) < 0 else "purchase"),
        "quantity": abs(trans.get("quantity", abs(trans.get("quantityChange", 0)))),
        "unitPrice": trans.get("unitPrice", product.get("unitPrice", product.get("price", 0)) if product else 0),
        "totalAmount": trans.get("totalAmount", trans.get("salesamount", 0)),
        "userId": str(trans.get("userId", "")),
        "userName": user.get("username", "") if user else "",
        "date": trans.get("date", trans.get("timestamp", datetime.now())).isoformat() if isinstance(trans.get("date", trans.get("timestamp")), datetime) else str(trans.get("date", trans.get("timestamp", datetime.now()))),
        "notes": trans.get("notes", "")
    }


@app.post("/transactions")
def create_transaction(data: TransactionCreate, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        product = db.Product.find_one({"_id": ObjectId(data.productId)})
    except:
        product = None
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Product not found",
                "message": f"Product with ID '{data.productId}' does not exist",
                "statusCode": 404
            }
        )

    current_stock = product.get("stockLevel", product.get("quantity", 0))
    unit_price = data.unitPrice if data.unitPrice is not None else product.get("unitPrice", product.get("price", 0))
    
    if data.type == "sale":
        if current_stock < data.quantity:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Insufficient stock",
                    "message": f"Insufficient stock. Available: {current_stock}, Requested: {data.quantity}",
                    "statusCode": 400
                }
            )
        new_stock = current_stock - data.quantity
        quantity_change = -data.quantity
    else:  # purchase
        new_stock = current_stock + data.quantity
        quantity_change = data.quantity

    # Update stock
    db.Product.update_one(
        {"_id": product["_id"]},
        {
            "$set": {
                "stockLevel": new_stock,
                "updatedAt": datetime.now()
            }
        }
    )

    # Create transaction
    transaction_id = db.Transaction.insert_one({
        "productId": product["_id"],
        "type": data.type,
        "quantity": data.quantity,
        "quantityChange": quantity_change,
        "unitPrice": unit_price,
        "totalAmount": unit_price * data.quantity,
        "userId": current_user["_id"],
        "userName": current_user["username"],
        "date": datetime.now(),
        "notes": data.notes
    }).inserted_id

    # Check if product fell below threshold and send email automatically
    db.check_and_send_low_stock_email(product["_id"])

    created_trans = db.Transaction.find_one({"_id": transaction_id})
    return {
        "id": str(transaction_id),
        "productId": str(created_trans["productId"]),
        "productName": product.get("name", ""),
        "productSku": product.get("sku", product.get("productCode", "")),
        "type": created_trans["type"],
        "quantity": created_trans["quantity"],
        "unitPrice": created_trans["unitPrice"],
        "totalAmount": created_trans["totalAmount"],
        "userId": str(created_trans["userId"]),
        "userName": created_trans["userName"],
        "date": created_trans["date"].isoformat(),
        "notes": created_trans.get("notes", ""),
        "message": "Transaction created successfully"
    }


@app.delete("/transactions/{id}")
def delete_transaction(id: str, current_user: dict = Depends(get_current_user)):
    try:
        from bson import ObjectId
        trans = db.Transaction.find_one({"_id": ObjectId(id)})
    except Exception as e:
        logging.error(f"Error finding transaction {id}: {str(e)}")
        trans = None
    
    if not trans:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Transaction not found",
                "message": f"Transaction with ID '{id}' does not exist",
                "statusCode": 404
            }
        )

    # Reverse stock change - handle both old and new field names
    try:
        product_id = trans.get("productId") or trans.get("productid")
        if product_id:
            product = db.Product.find_one({"_id": product_id})
            if product:
                current_stock = product.get("stockLevel", product.get("quantity", 0))
                # Get quantityChange (supports both old and new field names)
                quantity_change = trans.get("quantityChange") or trans.get("quantitychange", 0)
                
                # Reverse the change: if quantityChange was negative (sale), add back to stock
                # If quantityChange was positive (purchase), subtract from stock
                new_stock = current_stock - quantity_change
                
                # Ensure stock doesn't go negative
                if new_stock < 0:
                    new_stock = 0
                    logging.warning(f"Stock reversal would result in negative stock for product {product_id}, setting to 0")
                
                # Update stock - support both old and new field names
                update_data = {
                    "updatedAt": datetime.now(),
                    "updatedat": datetime.now()
                }
                
                # Update both field names for compatibility
                if "stockLevel" in product or "StockLevel" in str(product.keys()):
                    update_data["stockLevel"] = new_stock
                if "quantity" in product or "Quantity" in str(product.keys()):
                    update_data["quantity"] = new_stock
                
                db.Product.update_one(
                    {"_id": product["_id"]},
                    {"$set": update_data}
                )
                logging.info(f"Stock reversed for product {product_id}: {current_stock} -> {new_stock}")
        else:
            logging.warning(f"Transaction {id} has no productId, skipping stock reversal")
    except Exception as e:
        logging.error(f"Error reversing stock for transaction {id}: {str(e)}")
        # Continue with deletion even if stock reversal fails

    # Delete the transaction
    try:
        result = db.Transaction.delete_one({"_id": trans["_id"]})
        if result.deleted_count == 0:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "Transaction not found",
                    "message": f"Transaction with ID '{id}' could not be deleted",
                    "statusCode": 404
                }
            )
        return {"message": "Transaction deleted successfully"}
    except Exception as e:
        logging.error(f"Error deleting transaction {id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Internal Server Error",
                "message": f"Failed to delete transaction: {str(e)}",
                "statusCode": 500
            }
        )

# ======================================================
# STATISTICS/DASHBOARD APIs
# ======================================================

@app.get("/dashboard/stats")
def get_dashboard_stats(
    startDate: Optional[str] = Query(None),
    endDate: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    # Build date query
    date_query = {}
    if startDate:
        try:
            date_query["$gte"] = datetime.fromisoformat(startDate.replace("Z", "+00:00"))
        except:
            date_query["$gte"] = datetime.fromisoformat(startDate)
    if endDate:
        try:
            date_query["$lte"] = datetime.fromisoformat(endDate.replace("Z", "+00:00"))
        except:
            date_query["$lte"] = datetime.fromisoformat(endDate)
    
    transaction_query = {}
    if date_query:
        transaction_query["date"] = date_query
    
    # Get all products
    total_products = db.Product.count_documents({})
    
    # Get low stock count
    low_stock_count = db.Product.count_documents({
        "$expr": {"$lte": ["$stockLevel", "$minStockThreshold"]}
    })
    
    # Get transaction stats
    transactions = list(db.Transaction.find(transaction_query))
    
    total_sales = sum(t.get("totalAmount", 0) for t in transactions if t.get("type") == "sale" or (t.get("type") != "purchase" and t.get("quantityChange", 0) < 0))
    total_purchases = sum(t.get("totalAmount", 0) for t in transactions if t.get("type") == "purchase" or (t.get("type") != "sale" and t.get("quantityChange", 0) > 0))
    total_transactions = len(transactions)
    net_profit = total_sales - total_purchases
    
    return {
        "totalProducts": total_products,
        "lowStockCount": low_stock_count,
        "totalSales": total_sales,
        "totalPurchases": total_purchases,
        "netProfit": net_profit,
        "totalTransactions": total_transactions
    }


@app.get("/transactions/stats/sales")
def get_sales_stats(
    startDate: Optional[str] = Query(None),
    endDate: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    date_query = {}
    if startDate:
        try:
            date_query["$gte"] = datetime.fromisoformat(startDate.replace("Z", "+00:00"))
        except:
            date_query["$gte"] = datetime.fromisoformat(startDate)
    if endDate:
        try:
            date_query["$lte"] = datetime.fromisoformat(endDate.replace("Z", "+00:00"))
        except:
            date_query["$lte"] = datetime.fromisoformat(endDate)
    
    query = {"type": "sale"}
    if date_query:
        query["date"] = date_query
    
    # Also include transactions with negative quantityChange (legacy)
    if not date_query:
        query = {"$or": [{"type": "sale"}, {"quantityChange": {"$lt": 0}}]}
    else:
        query = {
            "$or": [
                {"type": "sale", "date": date_query},
                {"quantityChange": {"$lt": 0}, "date": date_query}
            ]
        }
    
    transactions = list(db.Transaction.find(query))
    
    total_sales = sum(t.get("totalAmount", t.get("salesamount", 0)) for t in transactions)
    transaction_count = len(transactions)
    average_sale_amount = total_sales / transaction_count if transaction_count > 0 else 0
    
    return {
        "totalSales": total_sales,
        "transactionCount": transaction_count,
        "averageSaleAmount": average_sale_amount
    }


@app.get("/transactions/stats/purchases")
def get_purchase_stats(
    startDate: Optional[str] = Query(None),
    endDate: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    date_query = {}
    if startDate:
        try:
            date_query["$gte"] = datetime.fromisoformat(startDate.replace("Z", "+00:00"))
        except:
            date_query["$gte"] = datetime.fromisoformat(startDate)
    if endDate:
        try:
            date_query["$lte"] = datetime.fromisoformat(endDate.replace("Z", "+00:00"))
        except:
            date_query["$lte"] = datetime.fromisoformat(endDate)
    
    query = {"type": "purchase"}
    if date_query:
        query["date"] = date_query
    
    # Also include transactions with positive quantityChange (legacy)
    if not date_query:
        query = {"$or": [{"type": "purchase"}, {"quantityChange": {"$gt": 0}}]}
    else:
        query = {
            "$or": [
                {"type": "purchase", "date": date_query},
                {"quantityChange": {"$gt": 0}, "date": date_query}
            ]
        }
    
    transactions = list(db.Transaction.find(query))
    
    total_purchases = sum(t.get("totalAmount", 0) for t in transactions)
    transaction_count = len(transactions)
    average_purchase_amount = total_purchases / transaction_count if transaction_count > 0 else 0
    
    return {
        "totalPurchases": total_purchases,
        "transactionCount": transaction_count,
        "averagePurchaseAmount": average_purchase_amount
    }

# ======================================================
# REPORTS APIs
# ======================================================

@app.get("/reports/inventory-summary")
def generate_inventory_summary_report(
    startDate: Optional[str] = Query(None),
    endDate: Optional[str] = Query(None),
    format: str = Query("json", pattern="^(json|csv|pdf)$"),
    current_user: dict = Depends(get_current_user)
):
    products = list(db.Product.find({}))
    
    result = []
    for product in products:
        result.append({
            "id": str(product["_id"]),
            "sku": product.get("sku", product.get("productCode", "")),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "supplier": product.get("supplier", ""),
            "unitPrice": product.get("unitPrice", product.get("price", 0)),
            "stockLevel": product.get("stockLevel", product.get("quantity", 0)),
            "minStockThreshold": product.get("minStockThreshold", product.get("minthreshold", 0)),
            "status": "Low Stock" if product.get("stockLevel", product.get("quantity", 0)) <= product.get("minStockThreshold", product.get("minthreshold", 0)) else "In Stock"
        })
    
    if format == "csv":
        import pandas as pd
        df = pd.DataFrame(result)
        csv_path = "inventory_summary_report.csv"
        df.to_csv(csv_path, index=False)
        return {
            "message": "Report generated successfully",
            "file": csv_path,
            "format": format
        }
    elif format == "pdf":
        # PDF generation would require additional libraries
        return {
            "error": "PDF format not yet implemented",
            "message": "Please use 'json' or 'csv' format",
            "statusCode": 400
        }
    
    return result


@app.get("/reports/transactions")
def generate_transaction_report(
    startDate: str = Query(...),
    endDate: str = Query(...),
    type: Optional[str] = Query(None, pattern="^(purchase|sale|all)$"),
    format: str = Query("json", pattern="^(json|csv|pdf)$"),
    current_user: dict = Depends(get_current_user)
):
    try:
        start = datetime.fromisoformat(startDate.replace("Z", "+00:00"))
    except:
        start = datetime.fromisoformat(startDate)
    try:
        end = datetime.fromisoformat(endDate.replace("Z", "+00:00"))
    except:
        end = datetime.fromisoformat(endDate)
    
    query = {
        "date": {
            "$gte": start,
            "$lte": end
        }
    }
    
    if type and type != "all":
        query["type"] = type
    
    # Sort by date or timestamp, handle missing fields gracefully
    try:
        transactions = list(db.Transaction.find(query).sort([("date", -1), ("timestamp", -1)]))
    except:
        # Fallback if sorting fails
        transactions = list(db.Transaction.find(query))
    
    result = []
    for trans in transactions:
        try:
            # Handle missing productId gracefully
            product_id = trans.get("productId") or trans.get("productid")
            if not product_id:
                # Skip transactions without productId
                continue
            
            product = db.Product.find_one({"_id": product_id})
            user_id = trans.get("userId") or trans.get("userid")
            user = db.User.find_one({"_id": user_id}) if user_id else None
            
            # Get date field (support both date and timestamp)
            trans_date = trans.get("date") or trans.get("timestamp")
            if isinstance(trans_date, datetime):
                date_str = trans_date.isoformat()
            elif trans_date:
                date_str = str(trans_date)
            else:
                date_str = datetime.now().isoformat()
            
            result.append({
                "id": str(trans["_id"]),
                "productId": str(product_id),
                "productName": product.get("name", "") if product else "",
                "productSku": product.get("sku", product.get("productCode", "")) if product else "",
                "type": trans.get("type", "sale" if trans.get("quantityChange", trans.get("quantitychange", 0)) < 0 else "purchase"),
                "quantity": abs(trans.get("quantity", abs(trans.get("quantityChange", trans.get("quantitychange", 0))))),
                "unitPrice": trans.get("unitPrice", trans.get("unitprice", product.get("unitPrice", product.get("price", 0)) if product else 0)),
                "totalAmount": trans.get("totalAmount", trans.get("totalamount", trans.get("salesamount", trans.get("salesAmount", 0)))),
                "userId": str(user_id) if user_id else "",
                "userName": user.get("username", "") if user else "",
                "date": date_str,
                "notes": trans.get("notes", "")
            })
        except Exception as e:
            # Log error but continue processing other transactions
            logging.error(f"Error processing transaction {trans.get('_id')}: {str(e)}")
            continue
    
    if format == "csv":
        import pandas as pd
        df = pd.DataFrame(result)
        csv_path = "transaction_report.csv"
        df.to_csv(csv_path, index=False)
        return {
            "message": "Report generated successfully",
            "file": csv_path,
            "format": format,
            "rows": len(result)
        }
    elif format == "pdf":
        return {
            "error": "PDF format not yet implemented",
            "message": "Please use 'json' or 'csv' format",
            "statusCode": 400
        }
    
    return result


@app.get("/reports/export/csv")
def export_inventory_report(current_user: dict = Depends(get_current_user)):
    df = db.export_inventory_report()
    return {
        "message": "Inventory report exported",
        "file": "inventory_report.csv",
        "rows": len(df)
    }


@app.get("/alerts/low-stock")
def low_stock_alerts(current_user: dict = Depends(get_current_user)):
    alerts = db.check_low_stock_alerts()
    
    # Format the response properly
    result = []
    for product in alerts:
        result.append({
            "id": str(product["_id"]),
            "sku": product.get("sku", product.get("productCode", "")),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "supplier": product.get("supplier", ""),
            "unitPrice": product.get("unitPrice", product.get("price", 0)),
            "stockLevel": product.get("stockLevel", product.get("quantity", 0)),
            "minStockThreshold": product.get("minStockThreshold", product.get("minthreshold", product.get("minThreshold", 0))),
            "createdAt": product.get("createdAt", product.get("createdat", datetime.now())).isoformat() if isinstance(product.get("createdAt", product.get("createdat")), datetime) else str(product.get("createdAt", product.get("createdat", datetime.now()))),
            "updatedAt": product.get("updatedAt", product.get("updatedat", datetime.now())).isoformat() if isinstance(product.get("updatedAt", product.get("updatedat")), datetime) else str(product.get("updatedAt", product.get("updatedat", datetime.now())))
        })
    
    # Send email notification if enabled
    if result:
        db.email_notifier.send_low_stock_alert(alerts)
    
    return result


@app.get("/alerts/settings")
def get_alert_settings(current_user: dict = Depends(get_current_user)):
    """
    Get alert settings (email notification status)
    """
    return {
        "enabled": db.email_notifier.enabled,
        "emailEnabled": db.email_notifier.enabled,
        "smsEnabled": False,  # SMS not implemented yet
        "recipientEmail": db.email_notifier.recipient_email if db.email_notifier.enabled else None
    }


@app.put("/alerts/settings")
def update_alert_settings(
    enabled: Optional[bool] = None,
    emailEnabled: Optional[bool] = None,
    smsEnabled: Optional[bool] = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Update alert settings
    """
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can update alert settings",
                "statusCode": 403
            }
        )
    
    if enabled is not None:
        db.email_notifier.enabled = enabled
    if emailEnabled is not None:
        db.email_notifier.enabled = emailEnabled
    if smsEnabled is not None:
        # SMS not implemented yet, just acknowledge the setting
        pass
    
    return {
        "message": "Alert settings updated successfully",
        "enabled": db.email_notifier.enabled,
        "emailEnabled": db.email_notifier.enabled,
        "smsEnabled": False
    }


# ======================================================
# EMAIL NOTIFICATION APIs
# ======================================================

class EmailConfig(BaseModel):
    sender_email: EmailStr
    sender_password: str
    recipient_email: EmailStr
    enabled: bool = True


@app.post("/email/configure")
def configure_email(config: EmailConfig, current_user: dict = Depends(get_current_user)):
    """
    Configure email settings for low stock alerts
    
    For Gmail:
    1. Enable 2-Step Verification in your Google Account
    2. Generate an App Password: https://myaccount.google.com/apppasswords
    3. Use the 16-character app password (not your regular password)
    """
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can configure email settings",
                "statusCode": 403
            }
        )
    
    db.email_notifier.configure(
        sender_email=config.sender_email,
        sender_password=config.sender_password,
        recipient_email=config.recipient_email,
        enabled=config.enabled
    )
    
    return {
        "message": "Email configuration updated successfully",
        "sender_email": config.sender_email,
        "recipient_email": config.recipient_email,
        "enabled": config.enabled
    }


@app.post("/email/test")
def test_email(current_user: dict = Depends(get_current_user)):
    """
    Send a test email to verify email configuration
    """
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can test email configuration",
                "statusCode": 403
            }
        )
    
    success = db.email_notifier.test_email_connection()
    
    if success:
        return {
            "message": "Test email sent successfully",
            "recipient": db.email_notifier.recipient_email
        }
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Email test failed",
                "message": "Check your email configuration and try again",
                "statusCode": 400
            }
        )


@app.get("/email/status")
def get_email_status(current_user: dict = Depends(get_current_user)):
    """
    Get current email configuration status (without showing password)
    """
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "error": "Forbidden",
                "message": "Only admins can view email status",
                "statusCode": 403
            }
        )
    
    return {
        "enabled": db.email_notifier.enabled,
        "sender_email": db.email_notifier.sender_email,
        "recipient_email": db.email_notifier.recipient_email,
        "configured": db.email_notifier.sender_email != "your-email@gmail.com"
    }
