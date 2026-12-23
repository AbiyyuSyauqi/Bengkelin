import unittest
from datetime import datetime, timedelta

from cli import build_services, seed
from database.repository import Repository
from models.customer import RegularCustomer
from models.mechanic import Mechanic
from models.part import Part
from models.payment import Payment
from models.service_order import ServiceOrder
from models.service_package import ServicePackage
from models.vehicle import Vehicle
from services.diagnosis_engine import DiagnosisEngine
from services.maintenance_predictor import MaintenancePredictor
from services.sample_data import populate


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repository(':memory:')
        self.addCleanup(self.repo.close)
        seed(self.repo)
        self.now = datetime(2026, 12, 14, 10)
        self.service, _ = build_services(self.repo, lambda: self.now)

    def order(self, key='A', package='REM', parts=None, plate='L 1002 BB', priority='Normal'):
        return self.service.create_order(dict(order_id=key, plate=plate, package_id=package,
                                              parts=parts or {}, priority=priority))

    def brake_schedule(self):
        car = self.repo.find(Vehicle, 'L 1002 BB')
        return next(i for i in self.service.advise(car, []) if i['part_id'] == 'REM')

    def test_target_changes_on_completion_only_for_used_category(self):
        check = self.order('CHECK')
        self.service.start(check.order_id)
        self.service.complete(check.order_id)
        self.assertIsNone(self.brake_schedule()['due_km'])
        self.service.update_odometer('L 1002 BB', 30000)
        order = self.order('X', parts={'REM': 1})
        preview = MaintenancePredictor.planned_targets(order.vehicle, order.odometer, order.usages)
        self.assertEqual(preview, {'REM': (50000, 365)})
        self.assertIsNone(self.brake_schedule()['due_km'])
        self.service.start('X')
        self.assertIsNone(self.brake_schedule()['due_km'])
        self.now += timedelta(days=1)
        self.service.complete('X')
        due = self.brake_schedule()
        self.assertEqual((due['due_km'], due['remaining_km'], due['last_order']), (50000, 20000, 'X'))
        self.assertEqual(due['due_date'], '2027-12-15')
        self.now += timedelta(days=2)
        self.service.pay('X', Payment('PS', order.total, 'Tunai', self.now))
        self.service.update_odometer('L 1002 BB', 42000)
        updated = self.brake_schedule()
        self.assertEqual((updated['due_km'], updated['remaining_km']), (50000, 8000))
        self.assertEqual(updated['due_date'], due['due_date'])
        self.order('Y', package='LISTRIK')
        self.service.start('Y')
        self.service.complete('Y')
        self.assertEqual(self.brake_schedule(), updated)

    def test_same_demo_clock_newer_mileage_takes_precedence(self):
        for key, km in (('ZZZ', 30000), ('AAA', 70000)):
            self.service.update_odometer('L 1002 BB', km)
            self.order(key, parts={'REM': 1})
            self.service.start(key)
            self.service.complete(key)
        self.assertEqual(self.brake_schedule()['due_km'], 90000)

    def test_change_queue_preserves_snapshots_and_stock(self):
        order = self.order(parts={'REM': 1})
        self.repo.save(Part('REM', 4, 150000, 1))
        self.repo.save(RegularCustomer('C02', 'Nama', '080'))
        draft = self.service.quote_revision('A', 'Tinggi', 'Catatan', {'REM': 2})
        self.assertEqual(draft.usages[0].unit_price, order.usages[0].unit_price)
        self.assertEqual(draft.customer_tier, 'VIP')
        self.assertEqual(self.repo.find(ServiceOrder, 'A').priority, 'Normal')
        with self.assertRaises(ValueError):
            self.service.revise_order('A', 'Tinggi', '', {'REM': 5})
        self.service.revise_order('A', 'Tinggi', 'Catatan', {'REM': 2})
        self.assertEqual(self.repo.find(Part, 'REM').stock, 4)
        self.assertEqual(self.repo.find(ServiceOrder, 'A').total, draft.total)
        self.service.start('A')
        with self.assertRaises(ValueError):
            self.service.revise_order('A', 'Normal', '', {})
        self.assertEqual(self.repo.find(Part, 'REM').stock, 2)

    def test_mechanic_conflicts_and_hours_are_distinct(self):
        self.order('FIRST', package='LISTRIK', plate='L 1001 AA', priority='Darurat')
        self.order('WAIT', package='LISTRIK', parts={'OLI': 1})
        blocked = self.service.plan_start('WAIT')
        self.assertIn('prioritas lebih tinggi', blocked.message)
        self.assertEqual(blocked.related[0].order_id, 'FIRST')
        self.service.start('FIRST')
        with self.assertRaisesRegex(ValueError, 'M02 mengerjakan FIRST'):
            self.service.start('WAIT')
        self.assertEqual(self.repo.find(Part, 'OLI').stock, 5)
        self.order('SAME', plate='L 1001 AA')
        self.assertIn('masih dikerjakan', self.service.plan_start('SAME').message)
        self.service.complete('FIRST')
        self.assertEqual(self.service.plan_start('WAIT').mechanic.mechanic_id, 'M02')
        self.now = self.now.replace(hour=16, minute=55)
        self.assertIn('jam tutup', self.service.plan_start('WAIT').message)
        self.now = self.now.replace(hour=7)
        self.assertIn('Bengkel tutup', self.service.plan_start('WAIT').message)
        self.now = self.now.replace(hour=10)
        mechanic = self.repo.find(Mechanic, 'M02')
        mechanic.set_active(False)
        self.repo.save(mechanic)
        self.assertTrue(self.service.plan_start('WAIT').manage_mechanics)

    def test_diagnosis_routes_each_area_to_its_catalog(self):
        with_sample = Repository(':memory:')
        self.addCleanup(with_sample.close)
        populate(with_sample)
        engine = DiagnosisEngine()
        packages = with_sample.query(ServicePackage)
        routes = {}
        for vehicle in with_sample.query(Vehicle)[:2]:
            for area in engine.areas(vehicle):
                package = area.package_for(packages)
                self.assertIsNotNone(with_sample.find(Part, area.part_id))
                routes[area.title] = (package.package_id, area.part_id)
        self.assertEqual(routes, {
            'Starter & kelistrikan': ('LISTRIK', 'AKI-01'),
            'Rem': ('REM', 'REM'),
            'Sistem pendingin': ('SERVIS', 'COOLANT'),
            'Ban & kemudi': ('BAN', 'BAN-16'),
            'Rantai & sproket': ('GANTI-RANTAI', 'RANTAI-KIT'),
            'Performa mesin': ('TUNE', 'BUSI'),
            'Kebocoran oli': ('SERVIS', 'OLI'),
            'Suspensi': ('SUSPENSI', 'BUSHING'),
        })
