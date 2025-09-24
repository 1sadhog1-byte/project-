import sqlite3
from datetime import datetime

class ServiceCenterDB:
    """Класс для работы с базой данных сервисного центра."""

    def __init__(self, db_name='service_center.db'):
        """Инициализация соединения с базой данных."""
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()
        print(f"База данных '{db_name}' подключена.")

    def create_tables(self):
        """Создание таблиц, если они не существуют."""
        # Таблица клиентов
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT,
                email TEXT
            )
        ''')

        # Таблица устройств
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                type TEXT NOT NULL, -- Ноутбук, ПК, Моноблок
                brand TEXT NOT NULL,
                model TEXT NOT NULL,
                serial_number TEXT UNIQUE,
                FOREIGN KEY (client_id) REFERENCES clients (id)
            )
        ''')

        # Таблица запчастей
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS spare_parts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE, -- Название запчасти
                price REAL NOT NULL, -- Цена за единицу
                quantity INTEGER DEFAULT 0 -- Количество на складе
            )
        ''')

        # Таблица заказов (основная)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL,
                device_id INTEGER NOT NULL,
                date_created TEXT DEFAULT CURRENT_TIMESTAMP, -- Дата создания заказа
                problem_description TEXT, -- Описание проблемы
                status TEXT DEFAULT 'Принят', -- Статус заказа
                cost_estimate REAL DEFAULT 0, -- Предварительная стоимость
                final_cost REAL, -- Финальная стоимость
                date_completed TEXT, -- Дата завершения
                FOREIGN KEY (client_id) REFERENCES clients (id),
                FOREIGN KEY (device_id) REFERENCES devices (id)
            )
        ''')

        # Таблица для учета использованных в заказе запчастей (связь многие-ко-многим)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS order_spare_parts (
                order_id INTEGER,
                spare_part_id INTEGER,
                quantity_used INTEGER NOT NULL,
                PRIMARY KEY (order_id, spare_part_id),
                FOREIGN KEY (order_id) REFERENCES orders (id),
                FOREIGN KEY (spare_part_id) REFERENCES spare_parts (id)
            )
        ''')
        self.conn.commit()
        print("Таблицы созданы/проверены.")

    # --- CRUD операции для Клиентов ---
    def add_client(self, full_name, phone, email=None):
        """Добавление нового клиента."""
        self.cursor.execute('''
            INSERT INTO clients (full_name, phone, email)
            VALUES (?, ?, ?)
        ''', (full_name, phone, email))
        self.conn.commit()
        print(f"Клиент '{full_name}' добавлен.")

    def get_all_clients(self):
        """Получение списка всех клиентов."""
        self.cursor.execute('SELECT * FROM clients')
        return self.cursor.fetchall()

    # --- CRUD операции для Устройств ---
    def add_device(self, client_id, device_type, brand, model, serial_number=None):
        """Добавление устройства клиента."""
        self.cursor.execute('''
            INSERT INTO devices (client_id, type, brand, model, serial_number)
            VALUES (?, ?, ?, ?, ?)
        ''', (client_id, device_type, brand, model, serial_number))
        self.conn.commit()
        print(f"Устройство {brand} {model} добавлено.")

    def get_client_devices(self, client_id):
        """Получение списка устройств клиента."""
        self.cursor.execute('SELECT * FROM devices WHERE client_id = ?', (client_id,))
        return self.cursor.fetchall()

    # --- CRUD операции для Запчастей ---
    def add_spare_part(self, name, price, quantity=0):
        """Добавление/обновление запчасти на склад."""
        # Используем INSERT OR REPLACE для упрощения
        self.cursor.execute('''
            INSERT OR REPLACE INTO spare_parts (name, price, quantity)
            VALUES (?, ?, COALESCE((SELECT quantity FROM spare_parts WHERE name = ?), 0) + ?)
        ''', (name, price, name, quantity))
        self.conn.commit()
        print(f"Запчасть '{name}' обновлена на складе.")

    def get_all_spare_parts(self):
        """Получение списка всех запчастей."""
        self.cursor.execute('SELECT * FROM spare_parts')
        return self.cursor.fetchall()

    # --- CRUD операции для Заказов ---
    def create_order(self, client_id, device_id, problem_description):
        """Создание нового заказа-наряда."""
        self.cursor.execute('''
            INSERT INTO orders (client_id, device_id, problem_description)
            VALUES (?, ?, ?)
        ''', (client_id, device_id, problem_description))
        self.conn.commit()
        print(f"Заказ-наряд №{self.cursor.lastrowid} создан.")
        return self.cursor.lastrowid

    def update_order_status(self, order_id, new_status, final_cost=None):
        """Обновление статуса заказа."""
        if new_status.lower() == 'выдан':
            date_completed = datetime.now().isoformat()
        else:
            date_completed = None

        self.cursor.execute('''
            UPDATE orders 
            SET status = ?, final_cost = ?, date_completed = ?
            WHERE id = ?
        ''', (new_status, final_cost, date_completed, order_id))
        self.conn.commit()
        print(f"Статус заказа №{order_id} изменен на '{new_status}'.")

    def add_spare_part_to_order(self, order_id, spare_part_id, quantity_used):
        """Добавление запчасти к заказу и списание со склада."""
        # 1. Добавляем запчасть в заказ
        self.cursor.execute('''
            INSERT OR REPLACE INTO order_spare_parts (order_id, spare_part_id, quantity_used)
            VALUES (?, ?, ?)
        ''', (order_id, spare_part_id, quantity_used))

        # 2. Списываем количество со склада
        self.cursor.execute('''
            UPDATE spare_parts 
            SET quantity = quantity - ? 
            WHERE id = ? AND quantity >= ?
        ''', (quantity_used, spare_part_id, quantity_used))

        if self.cursor.rowcount == 0:
            print("Ошибка: Недостаточно запчастей на складе!")
            self.conn.rollback()
        else:
            self.conn.commit()
            print(f"Запчасть добавлена в заказ №{order_id}.")

    def get_order_details(self, order_id):
        """Получение детальной информации о заказе."""
        # Информация о заказе, клиенте и устройстве
        self.cursor.execute('''
            SELECT o.id, o.date_created, o.problem_description, o.status, o.final_cost,
                   c.full_name, c.phone,
                   d.type, d.brand, d.model
            FROM orders o
            JOIN clients c ON o.client_id = c.id
            JOIN devices d ON o.device_id = d.id
            WHERE o.id = ?
        ''', (order_id,))
        order_info = self.cursor.fetchone()

        # Список запчастей в заказе
        self.cursor.execute('''
            SELECT sp.name, osp.quantity_used, sp.price
            FROM order_spare_parts osp
            JOIN spare_parts sp ON osp.spare_part_id = sp.id
            WHERE osp.order_id = ?
        ''', (order_id,))
        spare_parts_list = self.cursor.fetchall()

        return order_info, spare_parts_list

    def close_connection(self):
        """Закрытие соединения с базой данных."""
        self.conn.close()
        print("Соединение с базой данных закрыто.")

# --- Демонстрация работы системы ---
def main():
    # Создаем экземпляр базы данных
    db = ServiceCenterDB()

    try:
        # 1. Добавляем клиентов
        print("\n--- Добавление клиентов ---")
        db.add_client("Иванов Петр Сидорович", "+7-900-123-45-67", "ivanov@mail.ru")
        db.add_client("ООО 'Вектор'", "+7-900-765-43-21", "vector@company.com")

        # 2. Добавляем устройства для клиентов
        print("\n--- Добавление устройств ---")
        # Предположим, что Иванов имеет id=1, а ООО "Вектор" - id=2
        db.add_device(1, "Ноутбук", "Lenovo", "ThinkPad X1 Carbon", "SN123456")
        db.add_device(2, "Моноблок", "Apple", "iMac 27\"", "SN789012")

        # 3. Добавляем запчасти на склад
        print("\n--- Добавление запчастей на склад ---")
        db.add_spare_part("Оперативная память DDR4 8GB", 3500.00, 10)
        db.add_spare_part("SSD накопитель 500GB", 5500.00, 5)
        db.add_spare_part("Клавиатура для ноутбука", 2500.00, 3)

        # 4. Создаем заказ-наряд
        print("\n--- Создание заказа-наряда ---")
        new_order_id = db.create_order(1, 1, "Не включается, индикаторы мигают")

        # 5. Добавляем запчасти к заказу (после диагностики)
        print("\n--- Добавление запчастей к заказу ---")
        # Находим id запчастей (в реальной системе был бы поиск по имени)
        # Допустим, ОЗУ имеет id=1, SSD - id=2
        db.add_spare_part_to_order(new_order_id, 1, 1) # Использовали 1 планку ОЗУ
        db.add_spare_part_to_order(new_order_id, 2, 1) # Использовали 1 SSD

        # 6. Обновляем статус заказа и назначаем финальную стоимость
        print("\n--- Обновление статуса заказа ---")
        db.update_order_status(new_order_id, "Готов к выдаче", 15000.00)

        # 7. Просматриваем детали заказа
        print("\n--- Детали заказа ---")
        order_info, spare_parts = db.get_order_details(new_order_id)
        if order_info:
            print(f"Заказ №{order_info[0]} от {order_info[1]}")
            print(f"Клиент: {order_info[5]} ({order_info[6]})")
            print(f"Устройство: {order_info[7]} {order_info[8]} {order_info[9]}")
            print(f"Проблема: {order_info[2]}")
            print(f"Статус: {order_info[3]}")
            print(f"Итоговая стоимость: {order_info[4]} руб.")
            print("Использованные запчасти:")
            total_parts_cost = 0
            for part in spare_parts:
                cost = part[1] * part[2]
                total_parts_cost += cost
                print(f"  - {part[0]}: {part[1]} шт. x {part[2]} руб. = {cost} руб.")
            print(f"Общая стоимость запчастей: {total_parts_cost} руб.")
        else:
            print("Заказ не найден.")

        # 8. Выдаем заказ клиенту
        print("\n--- Выдача заказа клиенту ---")
        db.update_order_status(new_order_id, "Выдан")

        # 9. Просмотр остатков на складе
        print("\n--- Остатки на складе ---")
        parts = db.get_all_spare_parts()
        for part in parts:
            print(f"{part[1]}: {part[3]} шт. в наличии")

    except sqlite3.Error as e:
        print(f"Ошибка базы данных: {e}")
    finally:
        # Закрываем соединение
        db.close_connection()

if __name__ == "__main__":
    main()