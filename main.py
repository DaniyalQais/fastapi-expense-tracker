from fastapi import FastAPI, Depends, HTTPException, Query, status,Form
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
import models, schemas, crud
from fastapi.security import OAuth2PasswordRequestForm

from database import SessionLocal, engine, get_db
from datetime import datetime, timedelta
import pandas as pd
from prophet import Prophet
from models import Expense
import io
import matplotlib.pyplot as plt
import random
import numpy as np
from fastapi.responses import StreamingResponse
from models import User, LoginRequest
from schemas import UserCreate
from passlib.context import CryptContext

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-Powered Expense Tracker")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/expenses/", response_model=schemas.ExpenseResponse)
def create_expense(expense: schemas.ExpenseCreate, db: Session = Depends(get_db)):
    return crud.create_expense(db, expense)

@app.get("/expenses/", response_model=list[schemas.ExpenseResponse])
def get_expenses(category: str | None = Query(None), db: Session = Depends(get_db)):
    """
    Get all expenses or filter by category.
    Example: /expenses/?category=Food
    """
    if category:
        return crud.get_expenses_by_category(db, category)
    return crud.get_expenses(db)

@app.delete("/expenses/{expense_id}")
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    expense = crud.delete_expense(db, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    return {"message": "Expense deleted successfully"}

# 🧠 AI Suggestion Route
@app.get("/ai/suggestions")
def ai_suggestions(db: Session = Depends(get_db)):
    expenses = crud.get_expenses(db)
    if not expenses:
        return {"message": "No expenses found. Add some expenses to get insights."}

    # Convert expenses to pandas DataFrame
    data = [
        {"category": e.category, "amount": e.amount, "date": e.date}
        for e in expenses
    ]
    df = pd.DataFrame(data)

    # Calculate total spending by category
    category_summary = df.groupby("category")["amount"].sum().sort_values(ascending=False)
    total_spent = df["amount"].sum()

    # Get top 3 categories
    top_categories = category_summary.head(3).to_dict()

    # Build percentage breakdown
    percent_breakdown = {
        cat: round((amt / total_spent) * 100, 1)
        for cat, amt in top_categories.items()
    }

    # Create a friendly suggestion message
    if len(top_categories) == 1:
        suggestion = f"You’ve spent 100% of your budget on {list(top_categories.keys())[0]}. Try diversifying your spending."
    else:
        parts = [f"{cat} ({percent}%)" for cat, percent in percent_breakdown.items()]
        suggestion = f"Your biggest expenses are {', '.join(parts)}. Try balancing your spending next month."

    avg = df["amount"].mean()
    suggestion += f" Your average transaction is Rs {avg:.2f}."

    return {
        "total_spent": round(total_spent, 2),
        "top_categories": list(top_categories.keys()),
        "category_summary": category_summary.to_dict(),
        "percent_breakdown": percent_breakdown,
        "suggestion": suggestion
    }

@app.get("/ai/predict-next-month")
def predict_next_month(db: Session = Depends(get_db)):
    """
    Predict total spending for next month using Facebook Prophet.
    """
    expenses = crud.get_expenses(db)
    if not expenses:
        return {"error": "No data available for prediction"}

    # Convert to DataFrame
    df = pd.DataFrame([{"ds": e.date, "y": e.amount} for e in expenses])

    # Group by date
    df = df.groupby("ds")["y"].sum().reset_index()
    df["ds"] = pd.to_datetime(df["ds"]) 
    df = df.set_index("ds").resample("D").sum().fillna(0).reset_index()
    if len(df) < 2:
        if len(df) == 1:
            baseline_daily = float(df["y"].iloc[0])
            predicted_total = baseline_daily * 30
            return {
                "predicted_next_month_total": round(float(predicted_total), 2),
                "latest_data": df.tail(5).to_dict(orient="records"),
                "model_info": "Fallback baseline used: single-day total x30",
                "fallback_used": True,
                "fallback_method": "single_day_baseline"
            }
        return {"error": "No data available for prediction"}

    # Fit Prophet model
    try:
        model = Prophet()
        model.fit(df)

        # Forecast next 30 days
        future = model.make_future_dataframe(periods=30)
        forecast = model.predict(future)
    except Exception as e:
        return {"error": str(e)}

    # Get the next month’s prediction
    next_month = forecast.tail(30)
    predicted_total = next_month["yhat"].sum()

    return {
        "predicted_next_month_total": round(float(predicted_total), 2),
        "latest_data": df.tail(5).to_dict(orient="records"),
        "model_info": "Forecast based on Prophet (daily to monthly aggregation)"
    }
    
@app.get("/ai/forecast")
def forecast_next_month(db: Session = Depends(get_db)):
    expenses = db.query(Expense).all()

    if len(expenses) < 2:
        return {"error": "Not enough data to forecast"}

    # Convert to DataFrame
    df = pd.DataFrame([{
        "date": exp.date,
        "amount": exp.amount
    } for exp in expenses])

    # Group by MONTH
    df["month"] = df["date"].dt.to_period("M")
    monthly_df = df.groupby("month")["amount"].sum().reset_index()
    monthly_df["ds"] = monthly_df["month"].dt.to_timestamp()
    monthly_df["y"] = monthly_df["amount"]
    monthly_df = monthly_df[["ds", "y"]].sort_values("ds")

    if len(monthly_df) < 2:
        return {"error": "Need data from at least 2 different months"}

    # Prophet forecast
    model = Prophet()
    model.fit(monthly_df)

    future = model.make_future_dataframe(periods=1, freq="M")
    forecast = model.predict(future)

    # Get next month prediction
    next_month_value = float(forecast.tail(1)["yhat"].iloc[0])

    return {
        "predicted_next_month_total": round(next_month_value, 2),
        "samples_used": len(monthly_df),
        "monthly_data": monthly_df.to_dict(orient="records")
    }

@app.get("/ai/forecast/category")
def forecast_category(
    category: str = Query(...),
    db: Session = Depends(get_db)
):
    # 1. Filter expenses by category
    expenses = (
        db.query(Expense)
        .filter(Expense.category == category)
        .all()
    )

    if not expenses or len(expenses) < 2:
        return {"error": f"Not enough data to forecast '{category}'"}

    # 2. Prepare Prophet dataframe
    df = pd.DataFrame([
        {"ds": e.date, "y": e.amount}
        for e in expenses
    ])

    model = Prophet(daily_seasonality=False, weekly_seasonality=False, yearly_seasonality=False)
    model.fit(df)

    # 3. Predict next 30 days
    future = model.make_future_dataframe(periods=30)
    forecast = model.predict(future)

    next_month_total = float(forecast.tail(30)["yhat"].sum())
    next_month_total = max(next_month_total, 0.0)

    return {
        "category": category,
        "predicted_next_month_total": round(next_month_total, 2),
        "samples_used": len(df)
    }
    
@app.get("/ai/forecast/chart")
def forecast_chart(db: Session = Depends(get_db)):
    expenses = db.query(Expense).all()

    if not expenses or len(expenses) < 2:
        return {"error": "Not enough data to generate chart"}

    df = pd.DataFrame([
        {"ds": e.date, "y": e.amount}
        for e in expenses
    ])

    model = Prophet(
        daily_seasonality=False,
        weekly_seasonality=False,
        yearly_seasonality=False
    )
    model.fit(df)

    future = model.make_future_dataframe(periods=30)
    forecast = model.predict(future)

    # ------- PLOT -------
    plt.figure(figsize=(10, 5))
    plt.plot(df["ds"], df["y"], label="Actual Spending")
    plt.plot(forecast["ds"], forecast["yhat"], label="Forecast")
    plt.fill_between(forecast["ds"],
                     forecast["yhat_lower"],
                     forecast["yhat_upper"],
                     alpha=0.2,
                     label="Confidence Interval")

    plt.title("Expense Forecast (Next 30 Days)")
    plt.xlabel("Date")
    plt.ylabel("Amount")
    plt.legend()

    # Save to in-memory buffer
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches='tight')
    buf.seek(0)
    plt.close()

    return StreamingResponse(buf, media_type="image/png")    

import random
import numpy as np

@app.get("/ai/smart-suggestions")
def ai_smart_suggestions(db: Session = Depends(get_db)):
    expenses = db.query(Expense).all()

    if not expenses:
        return {"error": "No expenses found"}

    # Convert to DataFrame
    df = pd.DataFrame([{
        "category": exp.category,
        "amount": exp.amount,
        "date": exp.date
    } for exp in expenses])

    total = df["amount"].sum()

    # Category totals
    cat_totals = df.groupby("category")["amount"].sum().sort_values(ascending=False)

    top_cat = cat_totals.index[0]
    top_spend = cat_totals.iloc[0]

    # Recent vs old
    df["days_ago"] = (pd.Timestamp.utcnow() - df["date"]).dt.days

    recent = df[df["days_ago"] <= 30]
    older = df[df["days_ago"] > 30]

    growth_text = []
    for cat in cat_totals.index:
        r = recent[recent["category"] == cat]["amount"].sum()
        o = older[older["category"] == cat]["amount"].sum()

        if o == 0:
            growth = 100
        else:
            growth = ((r - o) / o) * 100

        if growth > 40:
            growth_text.append(f"Your spending in **{cat}** increased by {growth:.1f}% this month.")

    # Small wasteful transactions
    small_tx = df[df["amount"] < 200]
    small_count = len(small_tx)

    # -------------------------------
    #  AI-Generated Natural Advice
    # -------------------------------

    advice = []

    # 1. Major category insight
    major_templates = [
        f"You’re spending a large portion of your budget on **{top_cat}**. This category alone accounts for Rs {top_spend:.2f}. Consider reviewing it closely.",
        f"Most of your money goes into **{top_cat}**. You may want to reduce unnecessary purchases here."
    ]
    advice.append(random.choice(major_templates))

    # 2. Growth-based insights
    if growth_text:
        advice.extend(growth_text)

    # 3. Small transaction behavior
    if small_count > 5:
        advice.append(
            f"You made **{small_count} small purchases** under Rs 200. These add up quickly — try reducing impulse buys."
        )

    # 4. Financial habits
    habits_templates = [
        "Try following a weekly spending cap — it helps maintain discipline.",
        "Consider setting category-wise limits for better control.",
        "Review your receipts weekly to understand where your money is leaking.",
        "Try using cash for variable expenses — it reduces overspending."
    ]
    advice.append(random.choice(habits_templates))

    # 5. Encouragement / motivation
    motivation_templates = [
        "Small changes today can improve your savings significantly.",
        "You’re doing great — just stay consistent.",
        "Improving financial habits is a journey, not a race. Keep going!"
    ]
    advice.append(random.choice(motivation_templates))

    return {
        "total_spent": float(total),
        "top_category": top_cat,
        "category_summary": cat_totals.to_dict(),
        "small_transactions": small_count,
        "smart_suggestions": advice
    }
   

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

def hash_password(password: str):
    # bcrypt max length = 72 bytes
    password = password[:72]
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str):
    plain_password = plain_password[:72]
    return pwd_context.verify(plain_password, hashed_password)


SECRET_KEY = "4e4386df1ac47aa47db6c697f604d0b2dd7db30a1fd6a1488491a00fb5a6c684"   # change this!
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception

    return user

    

@app.post("/register")

def register(user: UserCreate, db: Session = Depends(get_db)):

    
    existing = db.query(User).filter(User.username == user.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    new_user = User(
        username=user.username,
        hashed_password=hash_password(user.password)
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User created successfully"}


@app.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == form_data.username).first()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = create_access_token({"sub": user.username})

    return {
        "access_token": token,
        "token_type": "bearer"
    }

@app.get("/expenses")
def get_expenses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Expense).filter(Expense.owner_id == current_user.id).all()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
    
    
