import streamlit as st
import requests
import uuid
import pandas as pd
import plotly.express as px
import extra_streamlit_components as stx
from datetime import date, datetime, timedelta

# PAGE CONFIGURATION
st.set_page_config(
    page_title="Hema Expense Tracker",
    page_icon="💜",
    layout="wide"
)

# FIREBASE CONFIGURATION
API_KEY = st.secrets["FIREBASE_API_KEY"]
PROJECT_ID = st.secrets["FIREBASE_PROJECT_ID"]

AUTH_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signUp"
REFRESH_URL = "https://securetoken.googleapis.com/v1/token"

BASE_URL = (
    f"https://firestore.googleapis.com/v1/projects/"
    f"{PROJECT_ID}/databases/(default)/documents"
)

cookie_manager = stx.CookieManager(key="expense_cookies")


# FIREBASE AUTHENTICATION
def create_user():
    response = requests.post(
        f"{AUTH_URL}?key={API_KEY}",
        json={"returnSecureToken": True},
        timeout=20
    )
    response.raise_for_status()
    return response.json()


def refresh_user(refresh_token):
    response = requests.post(
        f"{REFRESH_URL}?key={API_KEY}",
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        },
        timeout=20
    )
    response.raise_for_status()
    return response.json()


# USER SESSION
def get_user():

    if "uid" in st.session_state and "token" in st.session_state:
        return

    cookies = cookie_manager.get_all()

    # Wait for browser cookies to load
    if cookies is None:
        st.info("Loading your saved session...")
        st.stop()

    refresh_token = cookies.get("firebase_refresh")

    if refresh_token:

        try:
            user = refresh_user(refresh_token)

        except requests.RequestException:
            st.error(
                "Unable to restore your saved Firebase session. "
                "Please check your connection and try again."
            )
            st.stop()

    else:
        user = create_user()

    st.session_state.uid = (
        user.get("user_id") or user.get("localId")
    )

    st.session_state.token = (
        user.get("id_token") or user.get("idToken")
    )

    new_refresh_token = (
        user.get("refresh_token") or user.get("refreshToken")
    )

    if not st.session_state.uid or not st.session_state.token:
        st.error("Firebase authentication failed.")
        st.stop()

    if new_refresh_token:
        cookie_manager.set(
            "firebase_refresh",
            new_refresh_token,
            expires_at=datetime.now() + timedelta(days=365),
            path="/",
            same_site="lax",
            secure=True,
            key="save_firebase_refresh"
        )


# FIREBASE HEADERS
def headers():
    return {
        "Authorization": f"Bearer {st.session_state.token}",
        "Content-Type": "application/json"
    }


# EXPENSE COLLECTION URL
def expenses_url():
    return (
        f"{BASE_URL}/users/"
        f"{st.session_state.uid}/expenses"
    )


# ADD EXPENSE
def add_expense(amount, category, description, expense_date):

    document_id = str(uuid.uuid4())

    data = {
        "fields": {
            "amount": {"doubleValue": amount},
            "category": {"stringValue": category},
            "description": {"stringValue": description},
            "date": {"stringValue": str(expense_date)}
        }
    }

    response = requests.post(
        f"{expenses_url()}?documentId={document_id}",
        headers=headers(),
        json=data,
        timeout=20
    )

    response.raise_for_status()


# GET EXPENSES
def get_expenses():

    response = requests.get(
        expenses_url(),
        headers=headers(),
        timeout=20
    )

    response.raise_for_status()

    documents = response.json().get("documents", [])

    records = []

    for document in documents:

        fields = document.get("fields", {})

        records.append({
            "ID": document["name"].split("/")[-1],

            "Amount": fields.get(
                "amount", {}
            ).get("doubleValue", 0),

            "Category": fields.get(
                "category", {}
            ).get("stringValue", ""),

            "Description": fields.get(
                "description", {}
            ).get("stringValue", ""),

            "Date": fields.get(
                "date", {}
            ).get("stringValue", "")
        })

    return records


# DELETE EXPENSE
def delete_expense(document_id):

    response = requests.delete(
        f"{expenses_url()}/{document_id}",
        headers=headers(),
        timeout=20
    )

    response.raise_for_status()


# DATE FORMAT
def format_date(value):

    try:
        return datetime.strptime(
            str(value), "%Y-%m-%d"
        ).strftime("%d-%m-%Y")

    except (ValueError, TypeError):
        return str(value)


# MAIN APP
try:

    get_user()

    # TEMPORARY DEBUG INFORMATION
    st.write("Debug User ID:", st.session_state.uid)

    records = get_expenses()

    df = pd.DataFrame(records)

    if not df.empty:

        df["Date"] = pd.to_datetime(
            df["Date"], errors="coerce"
        )

        df["Amount"] = pd.to_numeric(
            df["Amount"], errors="coerce"
        ).fillna(0)

    # SIDEBAR
    st.sidebar.title("💜 Hema Tracker")

    st.sidebar.caption("Personal Finance Manager")

    page = st.sidebar.radio(
        "Navigation",
        [
            "🏠 Dashboard",
            "➕ Add New Expense",
            "📋 Expense History",
            "📊 Category Analysis",
            "📅 Monthly Report",
            "🗑️ Delete Expense"
        ]
    )

    st.title("💜 Hema Expense Tracker")

    st.caption(
        "Manage your expenses. Understand your spending."
    )

    # DASHBOARD
    if page == "🏠 Dashboard":

        st.subheader("🏠 Dashboard")

        if df.empty:

            st.info(
                "No expenses yet. Add your first expense!"
            )

        else:

            total = df["Amount"].sum()

            count = len(df)

            average = total / count

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "💰 Total Expenses",
                f"₹{total:,.2f}"
            )

            col2.metric(
                "🧾 Transactions",
                count
            )

            col3.metric(
                "📊 Average Expense",
                f"₹{average:,.2f}"
            )

            st.divider()

            st.subheader("📋 Recent Transactions")

            recent = df.sort_values(
                "Date", ascending=False
            ).head(5).copy()

            recent["Date"] = recent["Date"].dt.strftime(
                "%d-%m-%Y"
            )

            st.dataframe(
                recent[
                    ["Date", "Category", "Description", "Amount"]
                ],
                use_container_width=True,
                hide_index=True
            )

    # ADD EXPENSE
    elif page == "➕ Add New Expense":

        st.subheader("➕ Add New Expense")

        with st.form(
            "expense_form",
            clear_on_submit=True
        ):

            col1, col2 = st.columns(2)

            with col1:

                amount = st.number_input(
                    "Amount (₹)",
                    min_value=1.0,
                    step=10.0
                )

                category = st.selectbox(
                    "Category",
                    [
                        "Food",
                        "Shopping",
                        "Travel",
                        "Education",
                        "Bills",
                        "Health",
                        "Other"
                    ]
                )

            with col2:

                expense_date = st.date_input(
                    "Date",
                    value=date.today()
                )

                description = st.text_input(
                    "Description",
                    placeholder="What did you spend on?"
                )

            submitted = st.form_submit_button(
                "💜 Save Expense",
                use_container_width=True
            )

            if submitted:

                try:

                    add_expense(
                        amount,
                        category,
                        description,
                        expense_date
                    )

                    st.success(
                        "Expense saved successfully!"
                    )

                    st.rerun()

                except requests.RequestException as error:

                    st.error(
                        "Unable to save expense."
                    )

                    st.write(str(error))

    # EXPENSE HISTORY
    elif page == "📋 Expense History":

        st.subheader("📋 Expense History")

        if df.empty:

            st.info("No expenses available.")

        else:

            history = df.sort_values(
                "Date", ascending=False
            )[
                ["Date", "Category", "Description", "Amount"]
            ].copy()

            history["Date"] = history["Date"].dt.strftime(
                "%d-%m-%Y"
            )

            st.dataframe(
                history,
                use_container_width=True,
                hide_index=True
            )

    # CATEGORY ANALYSIS
    elif page == "📊 Category Analysis":

        st.subheader("📊 Category Analysis")

        if df.empty:

            st.info("No expenses available.")

        else:

            category_data = (
                df.groupby("Category")["Amount"]
                .sum()
                .reset_index()
            )

            fig = px.pie(
                category_data,
                names="Category",
                values="Amount",
                hole=0.45,
                title="Expenses by Category"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            st.dataframe(
                category_data,
                use_container_width=True,
                hide_index=True
            )

    # MONTHLY REPORT
    elif page == "📅 Monthly Report":

        st.subheader("📅 Monthly Report")

        if df.empty:

            st.info("No expenses available.")

        else:

            df["Month"] = df["Date"].dt.strftime(
                "%B %Y"
            )

            monthly = (
                df.groupby("Month")["Amount"]
                .sum()
                .reset_index()
            )

            monthly["SortDate"] = pd.to_datetime(
                monthly["Month"],
                format="%B %Y"
            )

            monthly = monthly.sort_values(
                "SortDate"
            )

            fig = px.bar(
                monthly,
                x="Month",
                y="Amount",
                title="Monthly Expenses"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            st.dataframe(
                monthly[["Month", "Amount"]],
                use_container_width=True,
                hide_index=True
            )

    # DELETE EXPENSE
    elif page == "🗑️ Delete Expense":

        st.subheader("🗑️ Delete Expense")

        if df.empty:

            st.info("No expenses available.")

        else:

            options = {
                f"{row['Category']} | "
                f"₹{row['Amount']:,.2f} | "
                f"{format_date(row['Date'])} | "
                f"{row['Description']}": row["ID"]

                for _, row in df.iterrows()
            }

            selected = st.selectbox(
                "Select an expense",
                list(options.keys())
            )

            if st.button(
                "🗑️ Delete Selected Expense"
            ):

                try:

                    delete_expense(
                        options[selected]
                    )

                    st.success(
                        "Expense deleted successfully!"
                    )

                    st.rerun()

                except requests.RequestException as error:

                    st.error(
                        "Unable to delete expense."
                    )

                    st.write(str(error))


except requests.RequestException as error:

    st.error(
        "Unable to connect to Firebase."
    )

    st.write(str(error))


except Exception as error:

    st.error(
        "Something went wrong."
    )

    st.write(str(error))
