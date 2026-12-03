from functools import wraps


def decor(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        print(25 * "*")
        result = func(*args, **kwargs)
        print(25 * "*")
        return result
    return wrapper


@decor
def show_welcome(name, minute_length):
    print(f"ДОБРО ПОЖАЛОВАТЬ В {name.upper()}")
    print(f"Демо-режим: 1 минута заведения = {minute_length} сек")


@decor
def show_menu():
    print("Выберите действие:\n"
          "1 - Создать учётку\n"
          "2 - Изменить учётку\n"
          "3 - Удалить учётку\n"
          "4 - Войти в учетку\n"
          "0 - Выход")


@decor
def show_admin_menu(extended, low_count):
    if low_count:
        print(f"ВНИМАНИЕ: ингредиентов ниже минимума: {low_count}. Открой пункт 10.")
    print("МЕНЮ АДМИНИСТРАТОРА\n"
          f"1 - {'ВСЕ заказы и чеки к ним' if extended else 'Последние 5 заказов'}\n"
          "2 - Добавить / изменить позицию\n"
          "3 - Удалить позицию\n"
          "4 - Балансы гостей\n"
          "5 - Загрузка кухни и залов\n"
          "6 - Меню по разделам с составами\n"
          "7 - Выручка заведения\n"
          f"8 - Расширенный просмотр: {'ВКЛ' if extended else 'ВЫКЛ'}\n"
          "9 - Склад: все ингредиенты\n"
          "10 - Что нужно закупить\n"
          "11 - Пополнить / изменить остаток\n"
          "0 - Выход")


@decor
def show_user_menu(login, balance):
    print(f"ГОСТЬ: {login} | Баланс: {balance} руб.\n"
          "1 - Разделы меню\n"
          "2 - Показать все меню\n"
          "3 - Купить чай, посуду или угощения\n"
          "4 - Забронировать чайную церемонию\n"
          "5 - Залы: свободные и занятые\n"
          "6 - Мои чеки\n"
          "7 - Пополнить баланс\n"
          "8 - Забрать готовое и завершить церемонии\n"
          "0 - Выход")


def ask(prompt):
    return input(prompt).strip()


def ask_int(prompt, low, high):
    try:
        value = int(input(prompt))
    except ValueError:
        print("Нужно ввести число.")
        return None
    if not low <= value <= high:
        print(f"Допустимо от {low} до {high}.")
        return None
    return value


def confirm(prompt):
    return input(f"{prompt} (y/n): ").strip().lower() == "y"


def show_message(message):
    print(message)


def show_error(message):
    print(f"ОШИБКА: {message}")


def show_sections(sections):
    print("\n-------- РАЗДЕЛЫ МЕНЮ --------")
    for number, (section, count) in enumerate(sections, start=1):
        print(f"{number}. {section} ({count} поз.)")


def show_items(section, rows, reveal=False):
    print(f"\n--- {section.upper()} ---")
    if not rows:
        print("Нет доступных позиций.")
        return
    for number, (item, price, unit, minutes, comp) in enumerate(rows, start=1):
        print(f"{number}. {item} - {price} руб. / {unit} ({minutes} мин)")
        if reveal and comp:
            print(f"   состав: {comp}")


def show_full_menu(data):
    if not data:
        print("Меню пустое.")
        return
    shown = 0
    for section, rows in data:
        show_items(section, rows, bool(rows and rows[0][4]))
        shown += len(rows)
    print(f"\nДоступно позиций: {shown}")


def show_orders(data, total, extended):
    if not data:
        print("Заказов пока нет.")
        return
    print(f"\n--- ЗАКАЗЫ И ЦЕРЕМОНИИ: показано {len(data)} из {total} ---")
    for number, (row, receipt) in enumerate(data, start=1):
        oid, user, section, item, qty, hall, price, status = row
        place = f", зал {hall}" if hall else ""
        print(f"{number}. [{oid}] {user}: [{section}] {item} x{qty}{place}, {price} руб. [{status}]")
        if extended:
            print("-" * 34)
            print(receipt if receipt else "Чек еще не сформирован: заказ в работе.")
            print("-" * 34)
    if not extended:
        print("Показаны только последние заказы. Пункт 8 включит все заказы и чеки.")


def show_stock(rows):
    print("\n--- СКЛАД: ВСЕ ИНГРЕДИЕНТЫ ---")
    for number, (name, amount, minimum) in enumerate(rows, start=1):
        mark = "  НУЖНА ЗАКУПКА" if amount <= minimum else ""
        print(f"{number}. {name}: {amount} г, минимум {minimum} г{mark}")
    print(f"Всего наименований: {len(rows)}")


def show_shortages(low, blocked):
    print("\n--- ЧТО НУЖНО ЗАКУПИТЬ ---")
    if low:
        for name, amount, minimum in sorted(low):
            print(f"{name}: осталось {amount} г при минимуме {minimum} г, докупить {max(0, minimum * 4 - amount)} г")
    else:
        print("Все ингредиенты в норме, закупка не требуется.")
    if blocked:
        print("\nПозиции, скрытые от гостей:")
        for section, item, missing in blocked:
            print(f"[{section}] {item}: не хватает {', '.join(missing)}")
    else:
        print("Все позиции меню доступны гостям.")


def show_halls(rows):
    print("\n-------- ЗАЛЫ ДЛЯ ЦЕРЕМОНИЙ --------")
    for hall, capacity, left in rows:
        if left is None:
            print(f"{hall} (до {capacity} гостей): свободен")
        else:
            print(f"{hall} (до {capacity} гостей): занят, осталось {left} мин")


def show_hall_choice(halls):
    print("\nСвободные залы:")
    for number, (hall, capacity) in enumerate(halls, start=1):
        print(f"{number}. {hall} (до {capacity} гостей)")


def show_kitchen(rows):
    print(f"\nАктивных заказов и церемоний: {len(rows)}")
    for oid, section, item, user, hall, left in rows:
        place = f", зал {hall}" if hall else ""
        print(f"{oid}: [{section}] {item} для {user}{place}, осталось {left} мин")


def show_receipts(receipts):
    print("\n--- МОИ ЧЕКИ ---" if receipts else "Чеков пока нет.")
    for content in receipts:
        print(content)
        print("-" * 34)


def show_balances(rows):
    print("\n--- БАЛАНСЫ ГОСТЕЙ ---")
    for login, value in rows:
        print(f"{login}: {value} руб.")


def show_revenue(count, total):
    print(f"\nЗавершено заказов и церемоний: {count}")
    print(f"Выручка: {total} руб.")


def show_completed(completed):
    print("\n=== ГОТОВО ===")
    for order, content in completed:
        print(f"[{order['id']}] {order['item']} для {order['user']} готово.")
        print("-" * 34)
        print(content)
        print("-" * 34)
