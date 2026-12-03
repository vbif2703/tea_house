import os
import time
import random
import sqlite3
from security import hash_password, verify_password

HOUSE_NAME = "Чайный таун"
DB_FILE = "tea_house.db"
RECEIPT_SUFFIX = "_receipts.txt"
ADMIN_LOGIN = "Admin"
CEREMONY_SECTION = "Чайные церемонии"
MINUTE_LENGTH = 1.0
LAST_ORDERS_LIMIT = 5

HALLS = {
    "Зал Бамбук": 4,
    "Зал Сакура": 6,
    "Зал Луна": 2,
    "Зал Дракон": 8,
    "Зал Пион": 4,
}

DEFAULT_MENU = {
    CEREMONY_SECTION: {
        "Гунфу ча на улунах": (900, "гость", 60),
        "Китайская церемония Пин Ча": (850, "гость", 45),
        "Японская церемония Тяною": (1100, "гость", 75),
        "Церемония с выдержанным пуэром": (950, "гость", 60),
        "Церемония с белым чаем": (880, "гость", 50),
        "Дегустация молочного улуна": (700, "гость", 40),
        "Зеленый чай по-корейски": (820, "гость", 50),
        "Вечерняя церемония при свечах": (1300, "гость", 90),
    },
    "Чай на дом": {
        "Те Гуань Инь": (450, "50 г", 2),
        "Да Хун Пао": (690, "50 г", 2),
        "Молочный улун": (420, "50 г", 2),
        "Дун Дин": (480, "50 г", 2),
        "Шу пуэр 2015": (520, "50 г", 2),
        "Шэн пуэр 2018": (560, "50 г", 2),
        "Лао Ча Тоу": (610, "50 г", 2),
        "Бай Му Дань": (470, "50 г", 2),
        "Шоу Мэй": (380, "50 г", 2),
        "Лун Цзин": (640, "50 г", 2),
        "Би Ло Чунь": (660, "50 г", 2),
        "Дянь Хун": (390, "50 г", 2),
        "Цзинь Цзюнь Мэй": (890, "50 г", 2),
        "Лапсанг Сушонг": (430, "50 г", 2),
        "Жасминовый зеленый": (330, "50 г", 2),
        "Иван-чай": (260, "50 г", 2),
        "Каркаде": (220, "50 г", 2),
        "Сенча": (520, "50 г", 2),
    },
    "Посуда для чая": {
        "Гайвань 120 мл": (1200, "шт", 3),
        "Исинский чайник 200 мл": (4500, "шт", 3),
        "Стеклянный чайник 600 мл": (1800, "шт", 3),
        "Чахай чаша справедливости": (1100, "шт", 3),
        "Чабань бамбуковый": (3200, "шт", 3),
        "Чайная доска с дренажом": (4200, "шт", 3),
        "Набор пиал 6 шт": (1500, "набор", 3),
        "Чайные пары вэньсян бэй": (1300, "набор", 3),
        "Ситечко для чая": (450, "шт", 3),
        "Чайная ложка ча-чи": (380, "шт", 3),
        "Щипцы для пиал": (420, "шт", 3),
        "Термос для чая 500 мл": (2100, "шт", 3),
        "Банка для хранения чая": (690, "шт", 3),
        "Подставка под чайник": (350, "шт", 3),
    },
    "Выпечка": {
        "Слойка с яблоком": (160, "100 г", 8),
        "Круассан": (180, "100 г", 8),
        "Круассан с миндалем": (220, "100 г", 8),
        "Булочка с корицей": (130, "100 г", 8),
        "Синнабон": (240, "100 г", 10),
        "Пирог с грушей": (210, "100 г", 10),
        "Овсяное печенье": (90, "100 г", 4),
        "Скон с изюмом": (150, "100 г", 7),
        "Лимонный кекс": (140, "100 г", 6),
        "Яблочный штрудель": (230, "100 г", 12),
    },
    "Сладости": {
        "Чизкейк": (250, "100 г", 4),
        "Тирамису": (270, "100 г", 4),
        "Медовик": (230, "100 г", 4),
        "Наполеон": (240, "100 г", 4),
        "Шоколадный фондан": (280, "100 г", 12),
        "Мороженое": (150, "100 г", 3),
        "Моти ассорти": (260, "100 г", 4),
        "Рахат-лукум": (180, "100 г", 3),
        "Пахлава": (200, "100 г", 3),
        "Мармелад ручной работы": (170, "100 г", 3),
        "Горький шоколад 70 процентов": (190, "100 г", 3),
    },
    "Сухофрукты": {
        "Курага": (140, "100 г", 2),
        "Чернослив": (150, "100 г", 2),
        "Светлый изюм": (110, "100 г", 2),
        "Королевские финики": (190, "100 г", 2),
        "Сушеный инжир": (210, "100 г", 2),
        "Сушеное манго": (230, "100 г", 2),
        "Вяленая клюква": (180, "100 г", 2),
        "Яблочные чипсы": (120, "100 г", 2),
    },
    "Орехи": {
        "Кешью": (220, "100 г", 2),
        "Миндаль": (210, "100 г", 2),
        "Грецкий орех": (190, "100 г", 2),
        "Фисташки": (260, "100 г", 2),
        "Пекан": (320, "100 г", 2),
        "Макадамия": (380, "100 г", 2),
        "Фундук": (230, "100 г", 2),
        "Кедровый орех": (340, "100 г", 2),
    },
    "Сытные закуски": {
        "Сэндвич с курицей": (280, "100 г", 10),
        "Сэндвич с тунцом": (300, "100 г", 10),
        "Киш лорен": (320, "100 г", 14),
        "Пирог с капустой": (190, "100 г", 9),
        "Хачапури мини": (340, "100 г", 15),
        "Брускетта с томатами": (250, "100 г", 8),
        "Круассан с лососем": (390, "100 г", 10),
        "Овощной ролл": (230, "100 г", 7),
        "Суп дня": (260, "100 г", 12),
    },
    "Сыры": {
        "Бри": (340, "100 г", 3),
        "Камамбер": (360, "100 г", 3),
        "Выдержанная гауда": (280, "100 г", 3),
        "Пармезан": (420, "100 г", 3),
        "Дорблю": (450, "100 г", 3),
        "Чеддер": (300, "100 г", 3),
        "Козий сыр": (380, "100 г", 3),
        "Сулугуни": (240, "100 г", 3),
    },
}

RECIPES = {
    "Слойка с яблоком": {"мука": 35, "сливочное масло": 20, "яблоки": 35, "сахар": 8, "корица": 2},
    "Круассан": {"мука": 45, "сливочное масло": 30, "молоко": 15, "дрожжи": 3, "сахар": 5, "соль": 2},
    "Круассан с миндалем": {"мука": 40, "сливочное масло": 25, "миндаль": 20, "сахарная пудра": 10, "яйцо": 5},
    "Булочка с корицей": {"мука": 45, "молоко": 20, "сливочное масло": 15, "корица": 5, "сахар": 12, "дрожжи": 3},
    "Синнабон": {"мука": 40, "корица": 6, "сливочный сыр": 20, "сахар": 14, "сливочное масло": 15, "яйцо": 5},
    "Пирог с грушей": {"мука": 35, "груша": 35, "сливочное масло": 15, "сахар": 10, "яйцо": 4, "разрыхлитель": 1},
    "Овсяное печенье": {"овсяные хлопья": 40, "мука": 20, "сливочное масло": 20, "сахар": 12, "изюм": 6, "мед": 2},
    "Скон с изюмом": {"мука": 45, "сливочное масло": 20, "изюм": 15, "молоко": 12, "сахар": 6, "разрыхлитель": 2},
    "Лимонный кекс": {"мука": 35, "лимон": 15, "сливочное масло": 20, "сахар": 20, "яйцо": 8, "лимонная цедра": 2},
    "Яблочный штрудель": {"тонкое тесто": 40, "яблоки": 35, "изюм": 10, "грецкий орех": 8, "корица": 2, "сахар": 5},
    "Чизкейк": {"сливочный сыр": 45, "песочная крошка": 20, "сливки": 15, "сахар": 12, "яйцо": 6, "ваниль": 2},
    "Тирамису": {"маскарпоне": 40, "печенье савоярди": 20, "кофе": 15, "яйцо": 10, "сахар": 10, "какао": 5},
    "Медовик": {"мед": 20, "мука": 30, "сметана": 25, "сливочное масло": 12, "сахар": 8, "яйцо": 5},
    "Наполеон": {"слоеное тесто": 45, "молоко": 25, "сливочное масло": 15, "сахар": 10, "яйцо": 4, "ваниль": 1},
    "Шоколадный фондан": {"темный шоколад": 35, "сливочное масло": 25, "яйцо": 15, "сахар": 15, "мука": 8, "какао": 2},
    "Мороженое": {"молоко": 45, "сливки": 30, "сахар": 15, "ваниль": 2, "яичный желток": 8},
    "Моти ассорти": {"рисовая мука": 40, "сахар": 20, "бобовая паста": 20, "сливки": 10, "манго": 8, "матча": 2},
    "Рахат-лукум": {"сахар": 45, "крахмал": 20, "фисташки": 20, "розовая вода": 10, "лимонная кислота": 5},
    "Пахлава": {"тесто фило": 35, "грецкий орех": 20, "фисташки": 15, "мед": 15, "сливочное масло": 12, "корица": 3},
    "Мармелад ручной работы": {"яблочное пюре": 50, "сахар": 30, "пектин": 5, "лимонный сок": 10, "ягодный сок": 5},
    "Горький шоколад 70 процентов": {"какао тертое": 45, "какао-масло": 25, "сахар": 25, "лецитин": 3, "ваниль": 2},
    "Сэндвич с курицей": {"хлеб": 35, "куриное филе": 30, "салат": 10, "помидор": 10, "сыр": 10, "соус": 5},
    "Сэндвич с тунцом": {"хлеб": 35, "тунец": 30, "яйцо": 10, "огурец": 10, "майонез": 10, "салат": 5},
    "Киш лорен": {"песочное тесто": 35, "бекон": 20, "сливки": 20, "яйцо": 10, "сыр грюйер": 12, "лук": 3},
    "Пирог с капустой": {"мука": 35, "капуста": 35, "лук": 10, "морковь": 8, "яйцо": 7, "растительное масло": 5},
    "Хачапури мини": {"мука": 30, "мацони": 20, "сулугуни": 25, "имеретинский сыр": 15, "яйцо": 5, "сливочное масло": 5},
    "Брускетта с томатами": {"чиабатта": 45, "помидоры": 35, "чеснок": 3, "базилик": 2, "оливковое масло": 14, "соль": 1},
    "Круассан с лососем": {"круассан": 45, "слабосоленый лосось": 25, "сливочный сыр": 20, "огурец": 8, "укроп": 2},
    "Овощной ролл": {"лаваш": 35, "огурец": 15, "перец": 15, "морковь": 10, "салат": 10, "творожный сыр": 15},
    "Суп дня": {"овощной бульон": 64, "картофель": 15, "морковь": 10, "лук": 8, "зелень": 2, "специи": 1},
}

users = {}
menu = {}
stock = {}
active_orders = []


def execute(query, params=()):
    db = sqlite3.connect(DB_FILE)
    try:
        db.execute(query, params)
        db.commit()
    finally:
        db.close()


def execute_many(query, rows):
    db = sqlite3.connect(DB_FILE)
    try:
        db.executemany(query, rows)
        db.commit()
    finally:
        db.close()


def fetch_all(query, params=()):
    db = sqlite3.connect(DB_FILE)
    try:
        return db.execute(query, params).fetchall()
    finally:
        db.close()


def init():
    execute("CREATE TABLE IF NOT EXISTS users (login TEXT PRIMARY KEY, password_hash TEXT NOT NULL, balance INTEGER NOT NULL)")
    execute("CREATE TABLE IF NOT EXISTS menu (section TEXT NOT NULL, item TEXT NOT NULL, price INTEGER NOT NULL, unit TEXT NOT NULL, minutes INTEGER NOT NULL, PRIMARY KEY (section, item))")
    execute("CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, login TEXT NOT NULL, section TEXT NOT NULL, item TEXT NOT NULL, qty INTEGER NOT NULL, price INTEGER NOT NULL, hall TEXT NOT NULL, minutes INTEGER NOT NULL, ready_at REAL NOT NULL, status TEXT NOT NULL)")
    execute("CREATE TABLE IF NOT EXISTS receipts (id TEXT PRIMARY KEY, login TEXT NOT NULL, content TEXT NOT NULL)")
    execute("CREATE TABLE IF NOT EXISTS ingredients (name TEXT PRIMARY KEY, amount INTEGER NOT NULL, minimum INTEGER NOT NULL)")
    load_users()
    load_menu()
    load_stock()
    load_orders()


def load_users():
    global users
    users = {login: {"password_hash": ph, "balance": balance}
             for login, ph, balance in fetch_all("SELECT login, password_hash, balance FROM users")}


def save_user(login):
    data = users[login]
    execute("INSERT OR REPLACE INTO users (login, password_hash, balance) VALUES (?, ?, ?)",
            (login, data["password_hash"], data["balance"]))


def load_menu():
    global menu
    menu = {}
    for section, item, price, unit, minutes in fetch_all("SELECT section, item, price, unit, minutes FROM menu"):
        menu.setdefault(section, {})[item] = (price, unit, minutes)
    if not menu:
        menu = {section: products.copy() for section, products in DEFAULT_MENU.items()}
    for section, products in menu.items():
        for item, (price, unit, minutes) in list(products.items()):
            if unit == "порция":
                products[item] = (price, "100 г", minutes)
    save_menu()


def save_menu():
    execute("DELETE FROM menu")
    rows = [(section, item, price, unit, minutes)
            for section, products in menu.items()
            for item, (price, unit, minutes) in products.items()]
    execute_many("INSERT INTO menu (section, item, price, unit, minutes) VALUES (?, ?, ?, ?, ?)", rows)


def default_stock():
    totals = {}
    for recipe in RECIPES.values():
        for name, amount in recipe.items():
            totals[name] = totals.get(name, 0) + amount
    return {name: (total * 20, total * 5) for name, total in totals.items()}


def load_stock():
    global stock
    stock = {name: (amount, minimum)
             for name, amount, minimum in fetch_all("SELECT name, amount, minimum FROM ingredients")}
    for name, value in default_stock().items():
        stock.setdefault(name, value)
    save_stock()


def save_stock():
    execute("DELETE FROM ingredients")
    execute_many("INSERT INTO ingredients (name, amount, minimum) VALUES (?, ?, ?)",
                 [(name, amount, minimum) for name, (amount, minimum) in stock.items()])


def load_orders():
    global active_orders
    active_orders = [{"id": oid, "user": login, "section": section, "item": item, "qty": qty,
                      "price": price, "hall": hall, "minutes": minutes, "ready_time": ready}
                     for oid, login, section, item, qty, price, hall, minutes, ready in
                     fetch_all("SELECT id, login, section, item, qty, price, hall, minutes, ready_at FROM orders WHERE status = 'active'")]


def save_order(order):
    execute("INSERT INTO orders (id, login, section, item, qty, price, hall, minutes, ready_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')",
            (order["id"], order["user"], order["section"], order["item"], order["qty"],
             order["price"], order["hall"], order["minutes"], order["ready_time"]))


def admin_exists():
    return ADMIN_LOGIN in users


def user_exists(login):
    return login in users


def create_admin(password):
    if len(password) < 4:
        return False, "Пароль должен быть не короче 4 символов."
    users[ADMIN_LOGIN] = {"password_hash": hash_password(password), "balance": 50000}
    save_user(ADMIN_LOGIN)
    return True, "Администратор создан. В базе сохранен только хеш пароля."


def register(login, password):
    if not login or ";" in login:
        return False, "Некорректное имя."
    if login in users:
        return False, "Такой гость уже зарегистрирован."
    if len(password) < 4:
        return False, "Пароль должен быть не короче 4 символов."
    users[login] = {"password_hash": hash_password(password), "balance": 0}
    save_user(login)
    return True, "Учетная запись успешно создана."


def authorize(login, password):
    if login in users and verify_password(password, users[login]["password_hash"]):
        return True, login == ADMIN_LOGIN
    return False, False


def change_account(login, password, new_login, new_password):
    ok, _ = authorize(login, password)
    if not ok:
        return False, "Неверный логин или пароль."
    if not new_login or len(new_password) < 4:
        return False, "Некорректные новые данные."
    if login == ADMIN_LOGIN and new_login != ADMIN_LOGIN:
        return False, "Логин администратора менять нельзя."
    if new_login != login and new_login in users:
        return False, "Такой логин уже занят."
    data = users.pop(login)
    data["password_hash"] = hash_password(new_password)
    users[new_login] = data
    execute("DELETE FROM users WHERE login = ?", (login,))
    save_user(new_login)
    execute("UPDATE orders SET login = ? WHERE login = ?", (new_login, login))
    execute("UPDATE receipts SET login = ? WHERE login = ?", (new_login, login))
    for order in active_orders:
        if order["user"] == login:
            order["user"] = new_login
    old_file = f"{login}{RECEIPT_SUFFIX}"
    new_file = f"{new_login}{RECEIPT_SUFFIX}"
    if old_file != new_file and os.path.exists(old_file):
        os.rename(old_file, new_file)
    return True, "Данные учетки изменены."


def delete_account(login, password):
    ok, _ = authorize(login, password)
    if not ok:
        return False, "Неверный логин или пароль."
    if login == ADMIN_LOGIN:
        return False, "Учетную запись Admin удалить нельзя."
    balance = users.pop(login)["balance"]
    execute("DELETE FROM users WHERE login = ?", (login,))
    execute("DELETE FROM orders WHERE login = ?", (login,))
    execute("DELETE FROM receipts WHERE login = ?", (login,))
    filename = f"{login}{RECEIPT_SUFFIX}"
    if os.path.exists(filename):
        os.remove(filename)
    return True, f"Заберите деньги со счета: {balance} руб. Учетка удалена."


def balance(login):
    return users[login]["balance"]


def balances():
    return [(login, data["balance"]) for login, data in users.items()]


def top_up(login, amount):
    users[login]["balance"] += amount
    save_user(login)
    return True, f"Баланс пополнен. Текущий баланс: {users[login]['balance']} руб."


def composition(item):
    return ", ".join(RECIPES.get(item, {}))


def can_make(item, qty=1):
    for name, amount in RECIPES.get(item, {}).items():
        if stock.get(name, (0, 0))[0] < amount * qty:
            return False
    return True


def consume(item, qty):
    for name, amount in RECIPES.get(item, {}).items():
        current, minimum = stock[name]
        stock[name] = (current - amount * qty, minimum)


def item_data(section, item):
    return menu[section][item]


def items(section, reveal=False):
    rows = []
    for item, (price, unit, minutes) in menu.get(section, {}).items():
        if reveal or can_make(item):
            rows.append((item, price, unit, minutes, composition(item) if reveal else ""))
    return rows


def sections(reveal=False):
    result = []
    for section in menu:
        rows = items(section, reveal)
        if rows:
            result.append((section, len(rows)))
    return result


def all_sections():
    return [(section, len(products)) for section, products in menu.items()]


def full_menu(reveal=False):
    data = []
    for section in menu:
        rows = items(section, reveal)
        if rows:
            data.append((section, rows))
    return data


def add_item(section, item, price, unit, minutes):
    if not section or not item:
        return False, "Название раздела и позиции не может быть пустым."
    menu.setdefault(section, {})[item] = (price, unit, minutes)
    save_menu()
    if item not in RECIPES:
        return True, "Позиция сохранена. Рецепта нет, склад по ней не расходуется."
    return True, f"Раздел '{section}': позиция '{item}' сохранена в базе данных."


def remove_item(section, item):
    if item not in menu.get(section, {}):
        return False, "Такой позиции нет в разделе."
    menu[section].pop(item)
    if not menu[section]:
        menu.pop(section)
    save_menu()
    return True, "Позиция удалена из базы данных."


def stock_rows():
    return [(name, amount, minimum) for name, (amount, minimum) in sorted(stock.items())]


def set_stock(name, amount):
    stock[name] = (amount, stock[name][1])
    save_stock()
    return True, f"{name}: остаток {amount} г сохранен."


def shortages():
    return [(name, amount, minimum) for name, (amount, minimum) in stock.items() if amount <= minimum]


def blocked():
    result = []
    for section, products in menu.items():
        for item in products:
            if item in RECIPES and not can_make(item):
                missing = [name for name, amount in RECIPES[item].items()
                           if stock.get(name, (0, 0))[0] < amount]
                result.append((section, item, missing))
    return result


def free_halls(guests):
    busy = {order["hall"] for order in active_orders if order["section"] == CEREMONY_SECTION}
    return [(hall, capacity) for hall, capacity in HALLS.items()
            if capacity >= guests and hall not in busy]


def halls_status():
    busy = {order["hall"]: order for order in active_orders if order["section"] == CEREMONY_SECTION}
    rows = []
    for hall, capacity in HALLS.items():
        if hall in busy:
            left = max(0, int((busy[hall]["ready_time"] - time.time()) / MINUTE_LENGTH))
            rows.append((hall, capacity, left))
        else:
            rows.append((hall, capacity, None))
    return rows


def kitchen_status():
    return [(order["id"], order["section"], order["item"], order["user"], order["hall"],
             max(0, int((order["ready_time"] - time.time()) / MINUTE_LENGTH)))
            for order in active_orders]


def generate_receipt_id():
    while True:
        receipt_id = f"TEA-{int(time.time())}-{random.randint(100000, 999999)}"
        if not fetch_all("SELECT id FROM orders WHERE id = ?", (receipt_id,)):
            return receipt_id


def place_order(login, section, item, qty, hall=""):
    price, unit, minutes = menu[section][item]
    total = price * qty
    if not can_make(item, qty):
        return False, "Сейчас этого нет в наличии: закончились ингредиенты."
    if users[login]["balance"] < total:
        return False, f"Недостаточно денег. Нужно {total} руб., у вас {users[login]['balance']} руб."
    users[login]["balance"] -= total
    save_user(login)
    consume(item, qty)
    save_stock()
    order = {"id": generate_receipt_id(), "user": login, "section": section, "item": item,
             "qty": qty, "price": total, "hall": hall, "minutes": minutes,
             "ready_time": time.time() + minutes * MINUTE_LENGTH}
    active_orders.append(order)
    save_order(order)
    if section == CEREMONY_SECTION:
        return True, (f"Церемония забронирована. Номер {order['id']}. Зал '{hall}', "
                      f"гостей {qty}, длительность {minutes} мин, итого {total} руб.")
    return True, (f"Заказ принят. Номер {order['id']}. {item}: {qty} x {price} руб. / {unit}. "
                  f"Итого {total} руб. Готовность через {minutes} мин.")


def receipt_text(order):
    if order["section"] == CEREMONY_SECTION:
        details = (f"ЗАЛ: {order['hall']}\n"
                   f"ГОСТЕЙ: {order['qty']}\n"
                   f"ДЛИТЕЛЬНОСТЬ: {order['minutes']} мин\n")
        status = "ЦЕРЕМОНИЯ ЗАВЕРШЕНА"
    else:
        details = f"КОЛИЧЕСТВО: {order['qty']}\n"
        status = "ВЫДАНО"
    return (f"ЧЕК N {order['id']}\n"
            f"{HOUSE_NAME.upper()}\n"
            f"КЛИЕНТ: {order['user']}\n"
            f"РАЗДЕЛ: {order['section']}\n"
            f"ПОЗИЦИЯ: {order['item']}\n"
            f"{details}"
            f"ИТОГО: {order['price']} руб.\n"
            f"СТАТУС: {status}\n"
            f"ВРЕМЯ: {time.strftime('%d.%m.%Y %H:%M:%S')}")


def save_receipt(login, receipt_id, content):
    execute("INSERT INTO receipts (id, login, content) VALUES (?, ?, ?)", (receipt_id, login, content))
    with open(f"{login}{RECEIPT_SUFFIX}", "a", encoding="utf-8") as file:
        file.write(content + "\n---\n")


def process_orders():
    now = time.time()
    completed = []
    for order in list(active_orders):
        if now >= order["ready_time"]:
            active_orders.remove(order)
            execute("UPDATE orders SET status = 'done' WHERE id = ?", (order["id"],))
            content = receipt_text(order)
            save_receipt(order["user"], order["id"], content)
            completed.append((order, content))
    return completed


def orders_rows(limit=None):
    rows = fetch_all("SELECT id, login, section, item, qty, hall, price, status FROM orders ORDER BY rowid DESC")
    total = len(rows)
    if limit is not None:
        rows = rows[:limit]
    return rows, total


def receipt_for(order_id):
    rows = fetch_all("SELECT content FROM receipts WHERE id = ?", (order_id,))
    return rows[0][0] if rows else ""


def user_receipts(login):
    return [row[0] for row in fetch_all("SELECT content FROM receipts WHERE login = ? ORDER BY rowid", (login,))]


def revenue():
    total = fetch_all("SELECT SUM(price) FROM orders WHERE status = 'done'")[0][0] or 0
    count = fetch_all("SELECT COUNT(*) FROM orders WHERE status = 'done'")[0][0]
    return count, total
