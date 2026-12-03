import time
from functools import wraps
import model
import view


def require_admin(func):
    @wraps(func)
    def wrapper(login, *args, **kwargs):
        if login != model.ADMIN_LOGIN:
            view.show_error("Доступ запрещен: нужны права администратора.")
            return None
        return func(login, *args, **kwargs)
    return wrapper


def timer(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        return result, round(time.time() - start, 4)
    return wrapper


@timer
def collect_orders():
    return model.process_orders()


def pick_section(reveal=False):
    sections = model.sections(reveal)
    if not sections:
        view.show_error("Сейчас нет доступных разделов.")
        return None
    view.show_sections(sections)
    choice = view.ask_int("Выбери раздел (0 - назад): ", 0, len(sections))
    if not choice:
        return None
    return sections[choice - 1][0]


def pick_item(section, reveal=False):
    rows = model.items(section, reveal)
    if not rows:
        view.show_error("В разделе нет доступных позиций.")
        return None
    view.show_items(section, rows, reveal)
    choice = view.ask_int("Выбери позицию (0 - назад): ", 0, len(rows))
    if not choice:
        return None
    return rows[choice - 1][0]


def handle_register():
    login = view.ask("Введи имя пользователя: ")
    password = view.ask("Введи пароль: ")
    ok, message = model.register(login, password)
    view.show_message(message) if ok else view.show_error(message)


def handle_change():
    login = view.ask("Введи свой логин: ")
    password = view.ask("Введи свой пароль: ")
    new_login = view.ask("Введи новое имя пользователя: ")
    new_password = view.ask("Введи новый пароль: ")
    ok, message = model.change_account(login, password, new_login, new_password)
    view.show_message(message) if ok else view.show_error(message)


def handle_delete():
    login = view.ask("Введи свой логин: ")
    password = view.ask("Введи свой пароль: ")
    if not view.confirm("Вы действительно хотите удалить учетку?"):
        view.show_message("Удаление отменено.")
        return
    ok, message = model.delete_account(login, password)
    view.show_message(message) if ok else view.show_error(message)


def handle_login():
    login = view.ask("Введи свой логин: ")
    password = view.ask("Введи свой пароль: ")
    ok, is_admin = model.authorize(login, password)
    if not ok:
        view.show_error("Неверный логин или пароль.")
        return
    view.show_message("Успешный вход!")
    if is_admin:
        admin_menu(login)
    else:
        user_menu(login)


def handle_buy(login):
    while True:
        section = pick_section()
        if not section:
            return
        if section == model.CEREMONY_SECTION:
            view.show_error("Церемонии бронируются отдельным пунктом меню.")
            continue
        item = pick_item(section)
        if not item:
            continue
        price, unit, minutes = model.item_data(section, item)
        qty = view.ask_int(f"Сколько взять ({unit})? ", 1, 50)
        if qty is None:
            return
        ok, message = model.place_order(login, section, item, qty)
        view.show_message(message) if ok else view.show_error(message)
        return


def handle_ceremony(login):
    rows = model.items(model.CEREMONY_SECTION)
    if not rows:
        view.show_error("Церемоний сейчас нет в меню.")
        return
    view.show_items(model.CEREMONY_SECTION, rows)
    choice = view.ask_int("Выбери церемонию (0 - назад): ", 0, len(rows))
    if not choice:
        return
    item = rows[choice - 1][0]
    guests = view.ask_int("Сколько гостей? ", 1, max(model.HALLS.values()))
    if guests is None:
        return
    halls = model.free_halls(guests)
    if not halls:
        view.show_error("Свободных залов под такое количество гостей нет.")
        view.show_halls(model.halls_status())
        return
    view.show_hall_choice(halls)
    index = view.ask_int("Выбери зал (0 - назад): ", 0, len(halls))
    if not index:
        return
    hall = halls[index - 1][0]
    price, unit, minutes = model.item_data(model.CEREMONY_SECTION, item)
    view.show_message(f"Цена {price} руб. за гостя, всего {price * guests} руб., длительность {minutes} мин.")
    if not view.confirm("Подтвердить бронь?"):
        view.show_message("Бронь отменена.")
        return
    ok, message = model.place_order(login, model.CEREMONY_SECTION, item, guests, hall)
    view.show_message(message) if ok else view.show_error(message)


@require_admin
def admin_menu(login):
    extended = False
    while True:
        low = model.shortages()
        view.show_admin_menu(extended, len(low))
        choice = view.ask("Выбери действие: ")

        if choice == "0":
            view.show_message("Выход из админ-панели...")
            break

        elif choice == "1":
            rows, total = model.orders_rows(None if extended else model.LAST_ORDERS_LIMIT)
            data = [(row, model.receipt_for(row[0]) if extended else "") for row in rows]
            view.show_orders(data, total, extended)

        elif choice == "2":
            sections = model.all_sections()
            view.show_sections(sections)
            view.show_message(f"{len(sections) + 1}. Создать новый раздел")
            index = view.ask_int("Выбери раздел: ", 1, len(sections) + 1)
            if index is None:
                continue
            if index == len(sections) + 1:
                section = view.ask("Название нового раздела: ")
            else:
                section = sections[index - 1][0]
            item = view.ask("Название позиции: ")
            price = view.ask_int("Цена: ", 0, 1000000)
            if price is None:
                continue
            unit = view.ask("Единица (шт, 50 г, 100 г, набор, гость): ") or "шт"
            minutes = view.ask_int("Время подготовки или длительность в минутах: ", 0, 600)
            if minutes is None:
                continue
            ok, message = model.add_item(section, item, price, unit, minutes)
            view.show_message(message) if ok else view.show_error(message)

        elif choice == "3":
            section = pick_section(True)
            if not section:
                continue
            item = pick_item(section, True)
            if not item:
                continue
            ok, message = model.remove_item(section, item)
            view.show_message(message) if ok else view.show_error(message)

        elif choice == "4":
            view.show_balances(model.balances())

        elif choice == "5":
            view.show_kitchen(model.kitchen_status())
            view.show_halls(model.halls_status())

        elif choice == "6":
            view.show_full_menu(model.full_menu(True))

        elif choice == "7":
            count, total = model.revenue()
            view.show_revenue(count, total)

        elif choice == "8":
            extended = not extended
            view.show_message("Расширенный просмотр включен." if extended else "Расширенный просмотр выключен.")

        elif choice == "9":
            view.show_stock(model.stock_rows())

        elif choice == "10":
            view.show_shortages(low, model.blocked())

        elif choice == "11":
            rows = model.stock_rows()
            view.show_stock(rows)
            index = view.ask_int("Номер ингредиента: ", 1, len(rows))
            if index is None:
                continue
            amount = view.ask_int("Новый остаток в граммах: ", 0, 1000000)
            if amount is None:
                continue
            ok, message = model.set_stock(rows[index - 1][0], amount)
            view.show_message(message)

        else:
            view.show_error("Неизвестная команда")


def user_menu(login):
    while model.user_exists(login):
        view.show_user_menu(login, model.balance(login))
        choice = view.ask("Выбор: ")

        if choice == "0":
            view.show_message("Выход из аккаунта...")
            break

        elif choice == "1":
            section = pick_section()
            if section:
                view.show_items(section, model.items(section))

        elif choice == "2":
            view.show_full_menu(model.full_menu())

        elif choice == "3":
            handle_buy(login)

        elif choice == "4":
            handle_ceremony(login)

        elif choice == "5":
            view.show_halls(model.halls_status())

        elif choice == "6":
            view.show_receipts(model.user_receipts(login))

        elif choice == "7":
            amount = view.ask_int("Сумма пополнения: ", 1, 1000000)
            if amount is not None:
                ok, message = model.top_up(login, amount)
                view.show_message(message)

        elif choice == "8":
            completed, duration = collect_orders()
            if completed:
                view.show_completed(completed)
                view.show_message(f"Проверка заняла {duration} сек.")
            else:
                view.show_message("Пока ничего не готово.")

        else:
            view.show_error("Неизвестная команда")


def run():
    model.init()
    if not model.admin_exists():
        view.show_message("Первый запуск: придумайте пароль администратора.")
        while True:
            password = view.ask("Пароль администратора: ")
            repeat = view.ask("Повторите пароль: ")
            if password != repeat:
                view.show_error("Пароли не совпадают.")
                continue
            ok, message = model.create_admin(password)
            if ok:
                view.show_message(message)
                break
            view.show_error(message)

    view.show_welcome(model.HOUSE_NAME, model.MINUTE_LENGTH)

    while True:
        view.show_menu()
        choice = view.ask("Выбери действие: ")

        if choice == "0":
            view.show_message("Чайный таун закрывается. До встречи!")
            break
        elif choice == "1":
            handle_register()
        elif choice == "2":
            handle_change()
        elif choice == "3":
            handle_delete()
        elif choice == "4":
            handle_login()
        else:
            view.show_error("Неизвестная команда")
