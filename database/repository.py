import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime
from models.customer import Customer, RegularCustomer, VIPCustomer
from models.vehicle import Vehicle, Car, Motorcycle
from models.mechanic import Mechanic
from models.service_package import ServicePackage
from models.part import Part, PartUsage
from models.payment import Payment
from models.service_order import ServiceOrder

class Repository:
    def __init__(self, path='bengkelin.db'):
        self.__connection = sqlite3.connect(str(path), isolation_level=None)
        self.__connection.row_factory = sqlite3.Row
        self.__connection.execute('PRAGMA foreign_keys=ON')
        self.__connection.executescript('''
        CREATE TABLE IF NOT EXISTS preferences(id TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS customers(id TEXT PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, kind TEXT NOT NULL, rate REAL NOT NULL CHECK(rate BETWEEN 0 AND 1));
        CREATE TABLE IF NOT EXISTS vehicles(id TEXT PRIMARY KEY, odometer INTEGER NOT NULL CHECK(odometer>=0), customer_id TEXT NOT NULL REFERENCES customers(id), kind TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mechanics(id TEXT PRIMARY KEY, skills TEXT NOT NULL, active INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS packages(id TEXT PRIMARY KEY, price INTEGER NOT NULL CHECK(price>=0), minutes INTEGER NOT NULL CHECK(minutes>0), skill TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS parts(id TEXT PRIMARY KEY, stock INTEGER NOT NULL CHECK(stock>=0), price INTEGER NOT NULL CHECK(price>=0), min_stock INTEGER NOT NULL CHECK(min_stock>=0));
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, plate TEXT NOT NULL REFERENCES vehicles(id), package_id TEXT NOT NULL REFERENCES packages(id), customer_id TEXT NOT NULL REFERENCES customers(id), odometer INTEGER NOT NULL, priority TEXT NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('Antrean','Dikerjakan','Selesai','Lunas')), mechanic_id TEXT REFERENCES mechanics(id), slot_start TEXT, slot_end TEXT, completed_at TEXT, labor INTEGER NOT NULL, minutes INTEGER NOT NULL, discount REAL NOT NULL, total INTEGER NOT NULL CHECK(total>=0));
        CREATE TABLE IF NOT EXISTS usages(order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE, part_id TEXT NOT NULL REFERENCES parts(id), qty INTEGER NOT NULL CHECK(qty>0), unit_price INTEGER NOT NULL CHECK(unit_price>=0), PRIMARY KEY(order_id,part_id));
        CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY, order_id TEXT NOT NULL UNIQUE REFERENCES orders(id), amount INTEGER NOT NULL CHECK(amount>=0), method TEXT NOT NULL, paid_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL, entity_id TEXT NOT NULL, description TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS one_active_mechanic ON orders(mechanic_id) WHERE status='Dikerjakan';
        CREATE UNIQUE INDEX IF NOT EXISTS one_active_vehicle ON orders(plate) WHERE status='Dikerjakan';
        ''')

        with self.transaction():
            for table, field, spec in (
                ('mechanics','name',"TEXT NOT NULL DEFAULT ''"),
                ('packages','name',"TEXT NOT NULL DEFAULT ''"),
                ('parts','name',"TEXT NOT NULL DEFAULT ''"),
                ('parts','category',"TEXT NOT NULL DEFAULT ''"),
                ('usages','category',"TEXT NOT NULL DEFAULT ''"),
                ('orders','notes',"TEXT NOT NULL DEFAULT ''"),
                ('orders','customer_tier',"TEXT NOT NULL DEFAULT '' CHECK(customer_tier IN ('', 'Reguler', 'VIP'))"),
            ):
                if field not in {r['name'] for r in self.__connection.execute(f'PRAGMA table_info({table})')}:
                    self.__connection.execute(f'ALTER TABLE {table} ADD COLUMN {field} {spec}')
            self.__connection.execute("UPDATE parts SET category=CASE WHEN id IN ('OLI','FILTER','REM') THEN id ELSE 'LAINNYA' END WHERE category=''")
            self.__connection.execute("UPDATE usages SET category=CASE WHEN part_id IN ('OLI','FILTER','REM') THEN part_id ELSE 'LAINNYA' END WHERE category=''")

            self.__connection.execute("""
                UPDATE orders SET customer_tier = CASE
                    WHEN (SELECT kind FROM customers WHERE id=orders.customer_id)='VIPCustomer' THEN 'VIP'
                    ELSE 'Reguler' END
                WHERE customer_tier=''
            """)

    def preference(self, name, default):
        row = self.__connection.execute('SELECT value FROM preferences WHERE id=?', (name,)).fetchone()
        return row['value'] if row is not None else default

    def set_preference(self, name, value):
        self.__upsert('preferences', {'id': name, 'value': value})

    def log(self, event_type, entity_id, description, timestamp=None):
        self.__connection.execute('INSERT INTO activity(event_type,entity_id,description,created_at) VALUES (?,?,?,?)',(event_type,entity_id,description,(timestamp or datetime.now()).isoformat()))

    def activity(self, entity_id=None):
        if entity_id is None:
            rows=self.__connection.execute('SELECT * FROM activity ORDER BY id DESC').fetchall()
        else:
            rows=self.__connection.execute('SELECT * FROM activity WHERE entity_id=? ORDER BY id DESC',(entity_id,)).fetchall()
        return [dict(row) for row in rows]

    def backup(self, path):
        target = sqlite3.connect(str(path))
        try:
            self.__connection.backup(target)
        finally:
            target.close()

    @contextmanager
    def transaction(self):
        if self.__connection.in_transaction:
            raise RuntimeError('Transaksi bersarang tidak didukung.')
        self.__connection.execute('BEGIN IMMEDIATE')
        try:
            yield self
            self.__connection.commit()
        except BaseException:
            self.__connection.rollback()
            raise

    def close(self):
        self.__connection.close()

    def __upsert(self, table, values):
        columns = list(values)
        updates = ','.join(f'{k}=excluded.{k}' for k in columns if k != 'id')
        sql = f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)}) ON CONFLICT(id) DO UPDATE SET {updates}"
        self.__connection.execute(sql, tuple(values.values()))

    def __table(self, entity_type):
        for base, table in ((Customer,'customers'),(Vehicle,'vehicles'),(Mechanic,'mechanics'),(ServicePackage,'packages'),(Part,'parts'),(ServiceOrder,'orders'),(Payment,'payments')):
            if issubclass(entity_type, base):
                return table
        raise TypeError('Tipe entitas tidak didukung.')

    def next_customer_id(self):
        row = self.__connection.execute("""
            SELECT COALESCE(MAX(CAST(substr(id, 2) AS INTEGER)), 0) AS last_number
            FROM customers
            WHERE id GLOB '[Cc][0-9]*' AND substr(id, 2) NOT GLOB '*[^0-9]*'
        """).fetchone()
        return f"C{row['last_number'] + 1:02d}"

    def register_customer(self, name, phone, *, vip=False):
        with self.transaction():
            customer_type = VIPCustomer if vip else RegularCustomer
            customer = customer_type(self.next_customer_id(), name, phone)
            self.__register(customer)
            return customer

    def register(self, entity):
        with self.transaction():
            self.__register(entity)

    def __register(self, entity):
        keys = {Customer: 'customer_id', Vehicle: 'plate', Mechanic: 'mechanic_id', ServicePackage: 'package_id', Part: 'part_id'}
        key = next((getattr(entity, field) for cls, field in keys.items() if isinstance(entity, cls)), None)
        if key is None:
            raise TypeError('Registrasi hanya untuk data master.')
        if self.find(type(entity), key, exact=False) is not None:
            raise ValueError(f'ID {key} sudah terdaftar.')
        self.save(entity)
        self.log('MASTER',key,f'{type(entity).__name__} ditambahkan')

    def save(self, entity):
        if not self.__connection.in_transaction:
            with self.transaction():
                self.save(entity)
            return
        if isinstance(entity, Customer):
            self.__upsert('customers', dict(id=entity.customer_id, name=entity.name, phone=entity.phone, kind=type(entity).__name__, rate=entity.discount_rate()))
        elif isinstance(entity, Vehicle):
            self.__upsert('vehicles', dict(id=entity.plate, odometer=entity.odometer, customer_id=entity.customer_id, kind=type(entity).__name__))
        elif isinstance(entity, Mechanic):
            self.__upsert('mechanics', dict(id=entity.mechanic_id, skills=json.dumps(sorted(entity.skills)), active=int(entity.active), name=entity.name))
        elif isinstance(entity, ServicePackage):
            self.__upsert('packages', dict(id=entity.package_id, price=entity.base_price, minutes=entity.base_minutes, skill=entity.skill, name=entity.name))
        elif isinstance(entity, Part):
            self.__upsert('parts', dict(id=entity.part_id, stock=entity.stock, price=entity.price, min_stock=entity.min_stock, name=entity.name, category=entity.category))
        elif isinstance(entity, ServiceOrder):
            o = entity
            self.__upsert('orders', dict(id=o.order_id, plate=o.vehicle.plate, package_id=o.package.package_id, customer_id=o.customer.customer_id, odometer=o.odometer, priority=o.priority, created_at=o.created_at.isoformat(), status=o.status, mechanic_id=o.mechanic.mechanic_id if o.mechanic else None, slot_start=o.slot[0].isoformat() if o.slot else None, slot_end=o.slot[1].isoformat() if o.slot else None, completed_at=o.completed_at.isoformat() if o.completed_at else None, labor=o.labor, minutes=o.minutes, discount=o.discount, total=o.total, notes=o.notes, customer_tier=o.customer_tier))
            self.__connection.execute('DELETE FROM usages WHERE order_id=?',(o.order_id,))
            self.__connection.executemany('INSERT INTO usages(order_id,part_id,qty,unit_price,category) VALUES (?,?,?,?,?)',[(o.order_id,p.part_id,p.qty,p.unit_price,p.category or p.part_id) for p in o.usages])
            if o.payment:
                p=o.payment
                existing=self.__connection.execute('SELECT * FROM payments WHERE order_id=?',(o.order_id,)).fetchone()
                values = (p.payment_id,o.order_id,p.amount,p.method,p.paid_at.isoformat())
                if existing is None:
                    self.__connection.execute('INSERT INTO payments VALUES (?,?,?,?,?)',values)
                elif tuple(existing) != values:
                    raise ValueError('Pembayaran historis tidak boleh diubah.')
        else:
            raise TypeError('Entitas tidak didukung; pembayaran/rincian disimpan melalui order.')

    def find(self, entity_type, id, exact=True):
        table=self.__table(entity_type)
        row=self.__connection.execute(f'SELECT * FROM {table} WHERE id=?',(id,)).fetchone()
        if row is None and table == 'vehicles':
            rows=self.__connection.execute("SELECT * FROM vehicles WHERE replace(upper(id),' ','')=?",(''.join(str(id).upper().split()),)).fetchall()
            if len(rows)>1: raise ValueError('Nomor plat ambigu; gunakan format yang tersimpan.')
            row=rows[0] if rows else None
        if row is None:
            return None
        result=self.__decode(table,row)
        return result if not exact or isinstance(result,entity_type) else None

    def query(self, entity_type, filters=None):
        table=self.__table(entity_type)
        filters=filters or {}
        allowed={r['name'] for r in self.__connection.execute(f'PRAGMA table_info({table})')}
        if not set(filters)<=allowed:
            raise ValueError('Filter tidak dikenal.')
        condition=' AND '.join(f'{k}=?' for k in filters)
        sql=f'SELECT * FROM {table}'+(' WHERE '+condition if condition else '')+' ORDER BY id'
        result=[self.__decode(table,r) for r in self.__connection.execute(sql,tuple(filters.values())).fetchall()]
        return [x for x in result if isinstance(x,entity_type)]

    def __decode(self, table, r):
        if table=='customers':
            return VIPCustomer(r['id'],r['name'],r['phone'],r['rate']) if r['kind']=='VIPCustomer' else RegularCustomer(r['id'],r['name'],r['phone'])
        if table=='vehicles':
            return (Car if r['kind']=='Car' else Motorcycle)(r['id'],r['odometer'],r['customer_id'])
        if table=='mechanics': return Mechanic(r['id'],json.loads(r['skills']),bool(r['active']),r['name'])
        if table=='packages': return ServicePackage(r['id'],r['price'],r['minutes'],r['skill'],r['name'])
        if table=='parts': return Part(r['id'],r['stock'],r['price'],r['min_stock'],r['name'],r['category'])
        if table=='payments': return Payment(r['id'],r['amount'],r['method'],datetime.fromisoformat(r['paid_at']))
        if table=='orders':
            usages=[PartUsage(x['part_id'],x['qty'],x['unit_price'],x['category']) for x in self.__connection.execute('SELECT * FROM usages WHERE order_id=? ORDER BY part_id',(r['id'],))]
            p=self.__connection.execute('SELECT * FROM payments WHERE order_id=?',(r['id'],)).fetchone()
            return ServiceOrder.restore(self.find(Vehicle,r['plate']), self.find(ServicePackage,r['package_id']), self.find(Customer,r['customer_id']),r,usages,self.find(Mechanic,r['mechanic_id']) if r['mechanic_id'] else None,self.__decode('payments',p) if p else None)
        raise TypeError('Tabel tidak didukung.')
