import sqlite3
import os
from datetime import datetime

class ProductDatabase:
    def __init__(self, db_path="visionpay.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT,
                category TEXT,
                price_per_unit REAL,
                weight_based BOOLEAN DEFAULT 0,
                price_per_kg REAL,
                barcode TEXT UNIQUE,
                unit TEXT DEFAULT 'piece',
                quantity INTEGER DEFAULT 100,
                min_stock_alert INTEGER DEFAULT 10,
                price_per_dozen REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id TEXT,
                cashier TEXT,
                total REAL,
                items_count INTEGER,
                timestamp TEXT,
                items_json TEXT,
                payment_method TEXT DEFAULT 'Cash',
                status TEXT DEFAULT 'Paid'
            )
        ''')

        # Migration: add new columns to existing databases
        for col, default in [("payment_method", "'Cash'"), ("status", "'Paid'")]:
            try:
                cursor.execute(f"ALTER TABLE transactions ADD COLUMN {col} TEXT DEFAULT {default}")
            except Exception:
                pass  # column already exists

        try:
            cursor.execute("ALTER TABLE products ADD COLUMN price_per_dozen REAL")
        except Exception:
            pass  # column already exists

        conn.commit()
        conn.close()
        print("Database initialized!")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM products")
        count = cursor.fetchone()[0]
        conn.close()
        if count == 0:
            print("Empty database — seeding default products...")
            self.seed_sample_data()
    
    def add_product(self, name, brand, category, price, weight_based=False,
                    price_per_kg=None, barcode=None, unit='piece',
                    quantity=100, min_stock_alert=10, price_per_dozen=None):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO products (name, brand, category, price_per_unit,
                weight_based, price_per_kg, barcode, unit, quantity, min_stock_alert,
                price_per_dozen)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (name, brand, category, price, weight_based,
                  price_per_kg, barcode, unit, quantity, min_stock_alert,
                  price_per_dozen))
            conn.commit()
            print(f"Product added: {name}")
        except sqlite3.IntegrityError:
            print(f"Product already exists: {name}")
        finally:
            conn.close()
    
    def get_product_by_name(self, name):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE name LIKE ?", (f"%{name}%",))
        result = cursor.fetchone()
        conn.close()
        return result
    
    def get_product_by_barcode(self, barcode):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE barcode=?", (barcode,))
        result = cursor.fetchone()
        conn.close()
        return result

    def get_all_products(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products")
        results = cursor.fetchall()
        conn.close()
        return results

    def get_product_by_id(self, product_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE id=?", (product_id,))
        result = cursor.fetchone()
        conn.close()
        return result

    def deduct_stock(self, product_id, quantity=1):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE products 
            SET quantity = MAX(0, quantity - ?) 
            WHERE id = ?
        ''', (quantity, product_id))
        conn.commit()
        conn.close()

    def get_low_stock_products(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM products 
            WHERE quantity <= min_stock_alert 
            AND weight_based = 0
        ''')
        results = cursor.fetchall()
        conn.close()
        return results

    def update_stock(self, product_id, add_quantity):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE products SET quantity = MAX(0, quantity + ?) WHERE id=?",
            (add_quantity, product_id)
        )
        conn.commit()
        conn.close()

    def get_stock_remark(self, product_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT quantity, min_stock_alert, weight_based FROM products WHERE id=?",
            (product_id,)
        )
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            return "Unknown"
        
        quantity, min_stock, is_weight = result
        
        if is_weight:
            return "✅ Available"
        
        if quantity == 0:
            return "⛔ Out of Stock"
        elif quantity <= min_stock * 0.3:
            return "🔴 Critical — Restock Immediately"
        elif quantity <= min_stock:
            return "🟡 Low Stock — Restock Needed"
        elif quantity <= min_stock * 2:
            return "🟠 About to Run Low"
        else:
            return "🟢 In Stock"

    def save_transaction(self, bill_id, cashier, total, items_count, items_json,
                         payment_method='Cash', status='Paid'):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO transactions (bill_id, cashier, total, items_count, timestamp,
                                      items_json, payment_method, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (bill_id, cashier, total, items_count,
              datetime.now().strftime("%d-%m-%Y %H:%M:%S"), items_json,
              payment_method, status))
        conn.commit()
        conn.close()

    def get_transactions(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM transactions ORDER BY id DESC")
        results = cursor.fetchall()
        conn.close()
        return results

    def get_today_revenue(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        today = datetime.now().strftime("%d-%m-%Y")
        cursor.execute(
            "SELECT SUM(total) FROM transactions WHERE timestamp LIKE ?",
            (f"{today}%",)
        )
        result = cursor.fetchone()[0]
        conn.close()
        return result or 0

    def get_today_transactions(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        today = datetime.now().strftime("%d-%m-%Y")
        cursor.execute(
            "SELECT COUNT(*) FROM transactions WHERE timestamp LIKE ?",
            (f"{today}%",)
        )
        result = cursor.fetchone()[0]
        conn.close()
        return result or 0

    def get_monthly_revenue(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        month = datetime.now().strftime("%m-%Y")
        cursor.execute(
            "SELECT SUM(total) FROM transactions WHERE timestamp LIKE ?",
            (f"%-{month}%",)
        )
        result = cursor.fetchone()[0]
        conn.close()
        return result or 0

    def update_product(self, pid, name, brand, category, price, 
                       weight_based, price_per_kg, unit, quantity, min_stock_alert):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE products SET name=?, brand=?, category=?, price_per_unit=?,
            weight_based=?, price_per_kg=?, unit=?, quantity=?, min_stock_alert=?
            WHERE id=?
        ''', (name, brand, category, price, weight_based, 
              price_per_kg, unit, quantity, min_stock_alert, pid))
        conn.commit()
        conn.close()

    def delete_product(self, product_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE id=?", (product_id,))
        conn.commit()
        conn.close()

    def clear_and_reseed(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products")
        conn.commit()
        conn.close()
        print("Database cleared!")
        self.seed_sample_data()
    
    def seed_sample_data(self):
        # VisionPay V2 model — 56 products across 3 billing categories
        # Format: name, brand, category, price_per_unit, weight_based, price_per_kg,
        #         barcode, unit, quantity, min_stock_alert, price_per_dozen

        packed_products = [
            ("Dove Soap",          "Dove",        "Packed", 150, False, None, None,         "piece", 50, 10, None),
            ("Colgate Toothpaste", "Colgate",     "Packed", 120, False, None, None,         "piece", 50, 10, None),
            ("Lays French Cheese", "Lays",        "Packed", 70,  False, None, "3000000004", "piece", 50, 10, None),
            ("CocoMo",             "LU",          "Packed", 30,  False, None, "3000000003", "piece", 50, 10, None),
            ("Chunkin Chocolate",  "Hilal",       "Packed", 50,  False, None, "3000000002", "piece", 0,  10, None),
            ("Prince Biscuit",     "LU",          "Packed", 30,  False, None, "3000000005", "piece", 0,  10, None),
            ("Candi Biscuit",      "Peek Freans", "Packed", 40,  False, None, "3000000001", "piece", 50, 10, None),
            ("Apple",              "Local",       "Packed", 60,  False, None, None,         "piece", 50, 10, None),
            ("Chilli",             "Local",       "Packed", 10,  False, None, None,         "piece", 50, 10, None),
            ("Lemon",              "Local",       "Packed", 10,  False, None, None,         "piece", 0,  10, None),

            # Noise classes — kept in catalogue, quantity=0 so they're never sellable
            ("chunka", "N/A", "Other", 0, False, None, None, "piece", 0, 10, None),
            ("kevi",   "N/A", "Other", 0, False, None, None, "piece", 0, 10, None),
            ("po",     "N/A", "Other", 0, False, None, None, "piece", 0, 10, None),
        ]

        # Sold per piece, but priced/marketed against a dozen — e.g. Rs.17/piece (Rs.200/dozen)
        dozen_products = [
            ("Banana", "Local",      "Dozen", 17, False, None, None, "piece", 50,  10, 200),
            ("Egg",    "Farm Fresh", "Dozen", 20, False, None, None, "piece", 100, 10, 240),
        ]

        weight_based_products = [
            # Active (in stock)
            ("Ginger",   "Local", "Vegetable", 0, True, 400, None, "kg", 999, 0, None),
            ("Capsicum", "Local", "Vegetable", 0, True, 200, None, "kg", 999, 0, None),
            ("Onion",    "Local", "Vegetable", 0, True, 120, None, "kg", 999, 0, None),
            ("Tomato",   "Local", "Vegetable", 0, True, 150, None, "kg", 999, 0, None),
            ("Potato",   "Local", "Vegetable", 0, True, 100, None, "kg", 999, 0, None),
            ("Garlic",   "Local", "Vegetable", 0, True, 600, None, "kg", 999, 0, None),

            # Inactive (quantity=0, hidden from demo)
            ("Apple Gourd",    "Local", "Vegetable", 0, True, 80,  None, "kg", 0, 0, None),
            ("Beans",          "Local", "Vegetable", 0, True, 200, None, "kg", 0, 0, None),
            ("Beetroot",       "Local", "Vegetable", 0, True, 120, None, "kg", 0, 0, None),
            ("Bitter Gourd",   "Local", "Vegetable", 0, True, 150, None, "kg", 0, 0, None),
            ("Cabbage",        "Local", "Vegetable", 0, True, 80,  None, "kg", 0, 0, None),
            ("Carrot",         "Local", "Vegetable", 0, True, 120, None, "kg", 0, 0, None),
            ("Cauliflower",    "Local", "Vegetable", 0, True, 100, None, "kg", 0, 0, None),
            ("Cucumber",       "Local", "Vegetable", 0, True, 80,  None, "kg", 0, 0, None),
            ("Eggplant",       "Local", "Vegetable", 0, True, 100, None, "kg", 0, 0, None),
            ("Lady Finger",    "Local", "Vegetable", 0, True, 150, None, "kg", 0, 0, None),
            ("Lettuce",        "Local", "Vegetable", 0, True, 200, None, "kg", 0, 0, None),
            ("Luffa Gourd",    "Local", "Vegetable", 0, True, 80,  None, "kg", 0, 0, None),
            ("Mint",           "Local", "Vegetable", 0, True, 50,  None, "kg", 0, 0, None),
            ("Peas",           "Local", "Vegetable", 0, True, 200, None, "kg", 0, 0, None),
            ("Pumpkin",        "Local", "Vegetable", 0, True, 60,  None, "kg", 0, 0, None),
            ("Purple Cabbage", "Local", "Vegetable", 0, True, 150, None, "kg", 0, 0, None),
            ("Radish",         "Local", "Vegetable", 0, True, 80,  None, "kg", 0, 0, None),
            ("Spinach",        "Local", "Vegetable", 0, True, 100, None, "kg", 0, 0, None),
            ("Taro Root",      "Local", "Vegetable", 0, True, 120, None, "kg", 0, 0, None),
            ("Turnip",         "Local", "Vegetable", 0, True, 80,  None, "kg", 0, 0, None),
            ("Zucchini",       "Local", "Vegetable", 0, True, 150, None, "kg", 0, 0, None),

            ("Japanese Plum",     "Local", "Fruit", 0, True, 400, None, "kg", 0, 0, None),
            ("Apricot",           "Local", "Fruit", 0, True, 350, None, "kg", 0, 0, None),
            ("Cantaloupe",        "Local", "Fruit", 0, True, 80,  None, "kg", 0, 0, None),
            ("Dates",             "Local", "Fruit", 0, True, 600, None, "kg", 0, 0, None),
            ("Grapes",            "Local", "Fruit", 0, True, 500, None, "kg", 0, 0, None),
            ("Guava",             "Local", "Fruit", 0, True, 150, None, "kg", 0, 0, None),
            ("Peach",             "Local", "Fruit", 0, True, 300, None, "kg", 0, 0, None),
            ("Pear",              "Local", "Fruit", 0, True, 250, None, "kg", 0, 0, None),
            ("Plum",              "Local", "Fruit", 0, True, 300, None, "kg", 0, 0, None),
            ("Strawberry",        "Local", "Fruit", 0, True, 800, None, "kg", 0, 0, None),
            ("Watermelon",        "Local", "Fruit", 0, True, 60,  None, "kg", 0, 0, None),
            ("Yellow Watermelon", "Local", "Fruit", 0, True, 60,  None, "kg", 0, 0, None),
            ("Pineapple",         "Local", "Fruit", 0, True, 200, None, "kg", 0, 0, None),
            ("Pomegranate",       "Local", "Fruit", 0, True, 400, None, "kg", 0, 0, None),
        ]

        for p in packed_products + dozen_products + weight_based_products:
            self.add_product(*p)

        total = len(packed_products) + len(dozen_products) + len(weight_based_products)
        print(f"\nAll products added!")
        print(f"Packed products: {len(packed_products)}")
        print(f"Dozen products: {len(dozen_products)}")
        print(f"Weight-based products: {len(weight_based_products)}")
        print(f"Total: {total}")


if __name__ == "__main__":
    db = ProductDatabase("visionpay.db")
    db.clear_and_reseed()
    
    print("\n=== All Products ===")
    products = db.get_all_products()
    for p in products:
        weight_type = "Weight-based" if p[5] else "Fixed price"
        qty = p[9] if len(p) > 9 else "N/A"
        price = f"Rs.{p[6]}/kg" if p[5] else f"Rs.{p[4]}/piece"
        remark = db.get_stock_remark(p[0])
        print(f"  {p[1]:<25} | {price:<15} | Stock: {qty:<5} | {remark}")