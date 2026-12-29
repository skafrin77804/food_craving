import streamlit as st
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime, date

st.set_page_config(page_title="Campus Cravings | Smart Canteen", page_icon="🍔", layout="wide")
DB = Path("campus_cravings.db")

SEED = [
    ("Veg Sandwich", "Snacks", 60, "🥪", 1),
    ("Cheese Burger", "Burgers", 90, "🍔", 1),
    ("French Fries", "Snacks", 70, "🍟", 1),
    ("Margherita Pizza", "Pizza", 140, "🍕", 1),
    ("Paneer Pizza", "Pizza", 180, "🍕", 1),
    ("Veg Fried Rice", "Meals", 100, "🍚", 1),
    ("Chicken Biryani", "Meals", 160, "🍗", 1),
    ("Masala Dosa", "South Indian", 65, "🥞", 1),
    ("Idli (2 pcs)", "South Indian", 35, "🍘", 1),
    ("Cold Coffee", "Drinks", 70, "🥤", 1),
    ("Lemon Juice", "Drinks", 40, "🍋", 1),
    ("Chocolate Brownie", "Desserts", 80, "🍫", 1),
]

def connect():
    return sqlite3.connect(DB, check_same_thread=False)

def setup():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS food (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE, category TEXT, price REAL, emoji TEXT, available INTEGER DEFAULT 1
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT, roll_no TEXT,
            items TEXT, total REAL, status TEXT, created_at TEXT
        )""")
        if con.execute("SELECT COUNT(*) FROM food").fetchone()[0] == 0:
            con.executemany("INSERT INTO food(name,category,price,emoji,available) VALUES(?,?,?,?,?)", SEED)

def query(sql, params=()):
    with connect() as con:
        return pd.read_sql_query(sql, con, params=params)

def rupees(amount):
    return f"₹{amount:,.2f}"

setup()
if "cart" not in st.session_state:
    st.session_state.cart = {}

st.sidebar.title("🍔 Campus Cravings")
st.sidebar.caption("Smart Canteen Management")
page = st.sidebar.radio("Navigate", [
    "Student Menu & Cart", "Dashboard", "Orders & Tracking", "Food Management"
])
st.sidebar.divider()
st.sidebar.caption("Fresh food. Fast campus service.")

food = query("SELECT * FROM food ORDER BY category, name")
orders = query("SELECT * FROM orders ORDER BY id DESC")

def status_icon(status):
    return {"Placed":"🟡", "Preparing":"🧑‍🍳", "Ready":"🟢", "Completed":"✅", "Cancelled":"❌"}.get(status, "•")

if page == "Student Menu & Cart":
    st.title("🍽️ Student Food Menu")
    st.write("Find your favourite campus meals, add them to your cart and place an order.")
    available = food[food.available == 1]
    search_col, cat_col = st.columns([2,1])
    with search_col:
        search = st.text_input("🔎 Search food", placeholder="Search burger, dosa, coffee...")
    with cat_col:
        categories = ["All categories"] + sorted(food.category.unique().tolist())
        category = st.selectbox("Category", categories)

    shown = available.copy()
    if search:
        shown = shown[shown.name.str.contains(search, case=False, na=False) |
                      shown.category.str.contains(search, case=False, na=False)]
    if category != "All categories":
        shown = shown[shown.category == category]

    menu_col, cart_col = st.columns([1.65, 1])
    with menu_col:
        st.subheader("Available food")
        if shown.empty:
            st.info("No matching available food items. Try another search.")
        else:
            cards = st.columns(2)
            for idx, (_, item) in enumerate(shown.iterrows()):
                with cards[idx % 2]:
                    with st.container(border=True):
                        st.markdown(f"### {item.emoji} {item['name']}")
                        st.caption(item.category)
                        st.markdown(f"**{rupees(item.price)}**")
                        qty = st.number_input("Quantity", min_value=1, max_value=20, value=1,
                                              key=f"qty_{int(item.id)}")
                        if st.button("Add to cart", key=f"add_{int(item.id)}", use_container_width=True):
                            st.session_state.cart[int(item.id)] = st.session_state.cart.get(int(item.id), 0) + int(qty)
                            st.toast(f"{item['name']} added to cart")

    with cart_col:
        st.subheader("🛒 Your cart")
        cart_items = []
        total = 0.0
        for food_id, qty in list(st.session_state.cart.items()):
            row = available[available.id == food_id]
            if row.empty:
                continue
            item = row.iloc[0]
            line_total = float(item.price) * qty
            total += line_total
            cart_items.append((food_id, item["name"], qty, float(item.price), line_total))
        if not cart_items:
            st.info("Your cart is empty. Add food items to continue.")
        else:
            for food_id, name, qty, price, line_total in cart_items:
                with st.container(border=True):
                    st.write(f"**{name}**")
                    st.caption(f"{qty} × {rupees(price)} = {rupees(line_total)}")
                    c1, c2, c3 = st.columns(3)
                    if c1.button("−", key=f"minus_{food_id}"):
                        if qty <= 1:
                            st.session_state.cart.pop(food_id, None)
                        else:
                            st.session_state.cart[food_id] = qty - 1
                        st.rerun()
                    c2.write(f"Qty: {qty}")
                    if c3.button("+", key=f"plus_{food_id}"):
                        st.session_state.cart[food_id] = min(20, qty + 1)
                        st.rerun()
            st.divider()
            st.markdown(f"### Bill total: {rupees(total)}")
            st.caption("Taxes/extra charges are not included in this demo bill.")
            with st.form("place_order_form"):
                student = st.text_input("Student name *")
                roll_no = st.text_input("Roll number / Student ID")
                place = st.form_submit_button("Generate bill & place order", type="primary", use_container_width=True)
                if place:
                    if not student.strip():
                        st.error("Please enter your name.")
                    else:
                        item_text = "; ".join([f"{name} x{qty}" for _, name, qty, _, _ in cart_items])
                        with connect() as con:
                            cur = con.execute(
                                "INSERT INTO orders(student,roll_no,items,total,status,created_at) VALUES(?,?,?,?,?,?)",
                                (student.strip(), roll_no.strip(), item_text, total, "Placed",
                                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                            )
                            order_id = cur.lastrowid
                        st.session_state.cart = {}
                        st.success(f"Order #{order_id} placed! Your bill total is {rupees(total)}.")
                        st.info("Track your order in the Orders & Tracking section.")
                        st.rerun()
            if st.button("Clear cart", use_container_width=True):
                st.session_state.cart = {}
                st.rerun()

elif page == "Dashboard":
    st.title("📊 Canteen Dashboard")
    st.write("Overview of canteen orders, sales and popular food items.")
    today = date.today().isoformat()
    today_orders = orders[orders.created_at.str.startswith(today)] if not orders.empty else orders
    total_sales = float(orders.total.sum()) if not orders.empty else 0
    total_orders = len(orders)
    pending = len(orders[orders.status.isin(["Placed", "Preparing", "Ready"])]) if not orders.empty else 0
    a,b,c,d = st.columns(4)
    a.metric("Total orders", total_orders)
    b.metric("Total sales", rupees(total_sales))
    c.metric("Today's orders", len(today_orders))
    d.metric("Pending orders", pending)

    left, right = st.columns(2)
    with left:
        st.subheader("Sales by day")
        if orders.empty:
            st.info("Sales chart will appear after orders are placed.")
        else:
            sales = orders.copy()
            sales["date"] = pd.to_datetime(sales.created_at).dt.date
            daily = sales.groupby("date", as_index=False).total.sum()
            st.bar_chart(daily.set_index("date")["total"])
    with right:
        st.subheader("Popular food items")
        counts = {}
        if not orders.empty:
            for order_items in orders.items:
                for part in str(order_items).split(";"):
                    if " x" in part:
                        name, quantity = part.rsplit(" x", 1)
                        try:
                            counts[name.strip()] = counts.get(name.strip(), 0) + int(quantity)
                        except ValueError:
                            pass
        if counts:
            popular = pd.DataFrame(sorted(counts.items(), key=lambda x: x[1], reverse=True)[:7],
                                   columns=["Food item", "Quantity sold"])
            st.bar_chart(popular.set_index("Food item"))
        else:
            st.info("Popular items will appear after the first order.")

    st.subheader("Recent order history")
    if orders.empty:
        st.info("No order history available yet.")
    else:
        recent = orders.head(10).copy()
        recent["total"] = recent.total.map(rupees)
        recent["status"] = recent.status.map(lambda x: f"{status_icon(x)} {x}")
        st.dataframe(recent[["id","student","roll_no","items","total","status","created_at"]],
                     use_container_width=True, hide_index=True)

elif page == "Orders & Tracking":
    st.title("📦 Orders & Tracking")
    st.write("Check order history and update the preparation status.")
    if orders.empty:
        st.info("No orders yet. Place an order from Student Menu & Cart.")
    else:
        status_filter = st.selectbox("Filter orders", ["All","Placed","Preparing","Ready","Completed","Cancelled"])
        filtered = orders if status_filter == "All" else orders[orders.status == status_filter]
        for _, order in filtered.iterrows():
            with st.expander(f"Order #{int(order.id)} · {order.student} · {rupees(order.total)} · {order.status}"):
                st.write(f"**Student ID:** {order.roll_no or 'Not provided'}")
                st.write(f"**Ordered items:** {order.items}")
                st.write(f"**Placed at:** {order.created_at}")
                st.markdown(f"**Current status:** {status_icon(order.status)} {order.status}")
                new_status = st.selectbox("Update status",
                    ["Placed","Preparing","Ready","Completed","Cancelled"],
                    index=["Placed","Preparing","Ready","Completed","Cancelled"].index(order.status),
                    key=f"status_{int(order.id)}")
                if st.button("Save status", key=f"save_{int(order.id)}"):
                    with connect() as con:
                        con.execute("UPDATE orders SET status=? WHERE id=?", (new_status, int(order.id)))
                    st.success("Order status updated.")
                    st.rerun()

elif page == "Food Management":
    st.title("🥗 Food Management")
    st.write("Manage food items, prices, categories and availability.")
    with st.expander("➕ Add new food item"):
        with st.form("add_food_form"):
            name = st.text_input("Food name")
            category = st.selectbox("Category", ["Snacks","Burgers","Pizza","Meals","South Indian","Drinks","Desserts","Other"])
            price = st.number_input("Price (₹)", min_value=1.0, value=50.0, step=5.0)
            emoji = st.text_input("Food icon / emoji", value="🍽️")
            add = st.form_submit_button("Add food item")
            if add:
                if not name.strip():
                    st.error("Food name is required.")
                else:
                    try:
                        with connect() as con:
                            con.execute("INSERT INTO food(name,category,price,emoji,available) VALUES(?,?,?,?,1)",
                                        (name.strip(), category, price, emoji))
                        st.success("Food item added.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("This food item already exists.")
    for _, item in food.iterrows():
        with st.container(border=True):
            x,y,z,w = st.columns([3,1,1,1])
            x.write(f"{item.emoji} **{item['name']}**")
            x.caption(item.category)
            y.write(rupees(item.price))
            z.write("Available" if item.available else "Unavailable")
            if w.button("Set unavailable" if item.available else "Make available", key=f"avail_{int(item.id)}"):
                with connect() as con:
                    con.execute("UPDATE food SET available=? WHERE id=?", (0 if item.available else 1, int(item.id)))
                st.rerun()

st.sidebar.divider()
st.sidebar.caption("Campus Cravings · Smart Canteen Management App")
