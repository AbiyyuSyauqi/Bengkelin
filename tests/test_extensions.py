import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime, timedelta
from database.repository import Repository
from models.customer import RegularCustomer
from models.vehicle import Vehicle, Car
from models.part import Part
from models.service_order import ServiceOrder
from models.payment import Payment
from services.stock_advisor import StockAdvisor
from cli import seed, build_services

class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.folder=TemporaryDirectory(); self.path=Path(self.folder.name)/'test.db'; self.repo=Repository(self.path); seed(self.repo)
        self.now=datetime(2026,12,9,10); self.service,self.report=build_services(self.repo,lambda:self.now,self.folder.name)
    def tearDown(self):
        self.repo.close(); self.folder.cleanup()
    def create(self,parts,plate='L 1002 BB'):
        return self.service.create_order(dict(plate=plate,package_id='SERVIS',parts=parts))
    def finish(self,order):
        self.service.start(order.order_id); self.service.complete(order.order_id); self.service.pay(order.order_id,Payment('PAY'+order.order_id,order.total,'Tunai',self.now))
    def test_plate_alias(self):
        self.assertEqual(self.repo.find(Vehicle,'l1002bb').plate,'L 1002 BB')
        with self.assertRaises(ValueError): self.repo.register(Car('L1002BB',20000,'C02'))
    def test_diagnosis_alias(self):
        v=self.repo.find(Vehicle,'L 1002 BB'); self.assertIn('aki lemah',self.service.advise(v,['susah starter','lampu redup'])[0]['cause'])
        self.assertEqual(self.service.advise(v,['indikasi kelistrikan'])[0]['score'],0)
    def test_category_snapshot(self):
        self.repo.register(Part('O-999',3,45000,1,'Oli sintetis','OLI'))
        o=self.create({'O-999':1}); self.finish(o)
        self.repo.save(Part('O-999',2,55000,1,'Oli sintetis','LAINNYA'))
        self.service.update_odometer('L1002BB',30000)
        self.assertEqual(next(i for i in self.service.advise(o.vehicle,[]) if i['part_id']=='OLI')['status'],'Jatuh tempo')
        self.assertEqual(self.repo.find(ServiceOrder,o.order_id).total,o.total)

    def test_maintenance_first_limit_and_inclusive_thresholds(self):
        order = self.create({'OLI': 1})
        self.finish(order)
        started = self.now

        def oil(days_elapsed, km):
            self.now = started + timedelta(days=days_elapsed)
            self.service.update_odometer(order.vehicle.plate, km)
            return next(item for item in self.service.advise(order.vehicle, []) if item['part_id'] == 'OLI')

        for days, km, status, reason in (
            (165, 28999, 'Belum jatuh tempo', 'Masih dalam interval'),
            (166, 28999, 'Mendekati', 'Sisa 14 hari'),
            (180, 28999, 'Jatuh tempo', 'Hari ini'),
            (181, 28999, 'Jatuh tempo', 'Lewat 1 hari'),
            (165, 29000, 'Mendekati', 'Sisa 1.000 km'),
            (166, 29000, 'Mendekati', 'Km dan tanggal dekat'),
            (165, 30000, 'Jatuh tempo', 'Target km tercapai'),
            (166, 30380, 'Jatuh tempo', 'Lewat 380 km'),
            (180, 30380, 'Jatuh tempo', 'Km dan tanggal tercapai'),
        ):
            with self.subTest(days=days, km=km):
                item = oil(days, km)
                self.assertEqual((item['status'], item['reason']), (status, reason))
                self.assertEqual(item['remaining_days'], 180 - days)
                self.assertEqual(item['remaining_km'], 30000 - km)
                self.assertEqual(item['due_date'], (started.date() + timedelta(days=180)).isoformat())

    def test_maintenance_warning_uses_vehicle_interval(self):
        order = self.create({'OLI': 1}, 'L 1001 AA')
        self.finish(order)
        for distance, expected in ((2699, 'Belum jatuh tempo'), (2700, 'Mendekati'), (3000, 'Jatuh tempo')):
            self.service.update_odometer(order.vehicle.plate, order.odometer + distance)
            items = self.service.advise(order.vehicle, [])
            oil = next(item for item in items if item['part_id'] == 'OLI')
            self.assertEqual(oil['status'], expected)
            for item in items:
                if item['part_id'] != 'OLI':
                    self.assertEqual(item['status'], 'Data belum cukup')
                    self.assertIsNone(item['remaining_km'])
    def test_quote_no_write(self):
        o=self.service.quote(dict(plate='L1002BB',package_id='SERVIS',odometer=25000,parts={'OLI':2})); self.assertEqual(o.total,225000)
        self.assertEqual(self.repo.query(ServiceOrder),[]); self.assertEqual(self.repo.find(Vehicle,'L1002BB').odometer,20000); self.assertEqual(self.repo.find(Part,'OLI').stock,5)
    def test_restock_advice(self):
        o=self.create({'OLI':3}); self.finish(o)
        row=next(x for x in StockAdvisor(self.repo,lambda:self.now).recommendations() if x['part'].part_id=='OLI')
        self.assertEqual(row['used'],3); self.assertEqual(row['target'],3); self.assertEqual(row['quantity'],1)
    def test_atomic_activity(self):
        o=self.create({'OLI':2}); self.finish(o)
        events=self.repo.activity(o.order_id); self.assertEqual(len(events),4)
        before=len(self.repo.activity())
        with self.assertRaises(RuntimeError):
            with self.repo.transaction(): self.repo.log('ORDER','FAKE','rollback'); raise RuntimeError('rollback')
        self.assertEqual(len(self.repo.activity()),before)
    def test_backup_persistence(self):
        self.create({'OLI':1}); dst=Path(self.folder.name)/'backup.db'; self.repo.backup(dst); clone=Repository(dst)
        try: self.assertEqual(len(clone.query(ServiceOrder)),1); self.assertEqual(clone.find(Part,'OLI').stock,5)
        finally: clone.close()
    def test_workload_balance(self):
        first=self.create({'OLI':1}); self.finish(first)
        second=self.create({'OLI':1},'L 1001 AA'); self.service.start(second.order_id)
        self.assertNotEqual(self.repo.find(ServiceOrder,first.order_id).mechanic.mechanic_id,self.repo.find(ServiceOrder,second.order_id).mechanic.mechanic_id)
    def test_old_database_migration(self):
        import sqlite3
        dst=Path(self.folder.name)/'legacy.db'; con=sqlite3.connect(dst); con.executescript("CREATE TABLE parts(id TEXT PRIMARY KEY,stock INTEGER,price INTEGER,min_stock INTEGER); INSERT INTO parts VALUES('OLI',5,50000,2);"); con.close()
        clone=Repository(dst)
        try: self.assertEqual(clone.find(Part,'OLI').category,'OLI'); self.assertEqual(clone.find(Part,'OLI').name,'OLI')
        finally: clone.close()

    def test_vip_is_scheduled_first_only_within_the_same_priority(self):
        regular = self.create({}, 'L 1001 AA')
        self.now = self.now.replace(minute=5)
        vip = self.create({})
        urgent = self.service.create_order({
            'plate': 'L 1001 AA', 'package_id': 'SERVIS', 'priority': 'Darurat'
        })

        self.now = self.now.replace(minute=6)
        urgent_vip = self.service.create_order({
            'plate': 'L 1002 BB', 'package_id': 'SERVIS', 'priority': 'Darurat'
        })
        with self.assertRaises(ValueError):
            self.service.start(vip.order_id)
        with self.assertRaises(ValueError):
            self.service.start(urgent_vip.order_id)
        self.finish(urgent)
        self.finish(urgent_vip)
        with self.assertRaises(ValueError):
            self.service.start(regular.order_id)

        self.repo.save(RegularCustomer(vip.customer.customer_id, vip.customer.name, vip.customer.phone))
        saved = self.repo.find(ServiceOrder, vip.order_id)
        self.assertEqual((saved.customer_tier, saved.total), ('VIP', vip.total))
        self.finish(vip)
        self.finish(regular)
        self.assertEqual(self.create({}).customer_tier, 'Reguler')
