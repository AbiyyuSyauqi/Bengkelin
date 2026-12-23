import unittest
from contextlib import closing
from datetime import datetime
from tempfile import TemporaryDirectory
from pathlib import Path
from models.customer import Customer, RegularCustomer, VIPCustomer
from models.vehicle import Vehicle, Car, Motorcycle
from models.part import Part, PartUsage
from models.payment import Payment
from models.service_order import ServiceOrder
from models.service_package import ServicePackage
from database.repository import Repository
from main import seed, build_services

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.path = Path(self.folder.name) / 'test.db'
        self.repo = Repository(self.path)
        seed(self.repo)
        self.now = datetime(2026, 12, 2, 9)
        self.service, self.report = build_services(self.repo, lambda: self.now, self.folder.name)

    def tearDown(self):
        self.repo.close()
        self.folder.cleanup()

    def order(self, key='O1', plate='L 1002 BB', parts=None, priority='Normal'):
        return self.service.create_order(dict(order_id=key, plate=plate, package_id='SERVIS', parts=parts or {'OLI': 2}, priority=priority))

    def test_abstraction(self):
        with self.assertRaises(TypeError): Customer('C', 'Nama', '081')
        with self.assertRaises(TypeError): Vehicle('L 1 A', 0, 'C')

    def test_customer_id_starts_at_one_and_ignores_legacy_codes(self):
        repo = Repository(':memory:')
        self.addCleanup(repo.close)
        self.assertEqual(repo.next_customer_id(), 'C01')
        with self.assertRaises(ValueError):
            repo.register_customer('', '081')
        self.assertEqual(repo.register_customer('Ana', '081').customer_id, 'C01')
        for code in ('C99', 'C500-X', 'VIP900', 'C9'):
            repo.register(RegularCustomer(code, 'Lama', '082'))
        customer = repo.register_customer('Budi', '083', vip=True)
        self.assertIsInstance(customer, VIPCustomer)
        self.assertEqual(customer.customer_id, 'C100')
        self.assertEqual(repo.next_customer_id(), 'C101')
        self.assertEqual(len(repo.activity('C100')), 1)

    def test_customer_id_is_assigned_on_save_across_connections(self):
        with closing(Repository(self.path)) as other:
            self.assertEqual(self.repo.next_customer_id(), 'C03')
            self.assertEqual(other.next_customer_id(), 'C03')
            first = other.register_customer('Pertama', '081')
            second = self.repo.register_customer('Kedua', '082')
            self.assertEqual((first.customer_id, second.customer_id), ('C03', 'C04'))
            self.assertEqual(self.repo.find(Customer, 'C03').name, 'Pertama')
            self.assertEqual(other.find(Customer, 'C04').name, 'Kedua')

    def test_polymorphism(self):
        self.assertEqual(RegularCustomer('A', 'A', '1').discount_rate(), 0)
        self.assertEqual(VIPCustomer('B', 'B', '2').discount_rate(), 0.1)
        package = ServicePackage('X', 100000, 40, 'mesin')
        self.assertEqual(package.quote(Car('L 1 A', 0, 'A')), (150000, 60))
        self.assertEqual(package.quote(Motorcycle('L 2 A', 0, 'A')), (100000, 40))

    def test_stock(self):
        part = Part('X', 3, 1000, 2)
        with self.assertRaises(AttributeError): part.stock = 10
        with self.assertRaises(ValueError): part.deduct(4)
        part.deduct(1)
        self.assertTrue(part.low_stock())
        self.assertEqual(PartUsage('X', 2, 1000).subtotal(), 2000)

    def test_transaction(self):
        order = self.order()
        self.assertEqual(order.total, 225000)
        self.assertEqual(self.repo.find(Part, 'OLI').stock, 5)
        with self.assertRaises(ValueError): self.service.complete(order.order_id)
        self.service.start(order.order_id)
        self.assertEqual(self.repo.find(Part, 'OLI').stock, 3)
        self.service.complete(order.order_id)
        self.service.pay(order.order_id, Payment('P1', order.total, 'Tunai', self.now))
        with self.assertRaises(ValueError): self.service.pay(order.order_id, Payment('P2', order.total, 'Tunai', self.now))
        self.assertEqual(self.report.summarize()['revenue'], 225000)
        self.assertTrue(Path(self.report.export_csv()).is_file())
        self.assertTrue(Path(self.report.export_receipt(order.order_id)).is_file())
        with self.repo.transaction():
            self.assertEqual(self.repo.find(ServiceOrder, order.order_id).status, 'Lunas')

    def test_rollback(self):
        self.order('O1', parts={'OLI': 4})
        self.order('O2', 'L 1001 AA', {'FILTER': 2, 'OLI': 4})
        self.service.start('O1')
        with self.assertRaises(ValueError): self.service.start('O2')
        self.assertEqual(self.repo.find(Part, 'FILTER').stock, 5)
        self.assertEqual(self.repo.find(ServiceOrder, 'O2').status, 'Antrean')

    def test_diagnosis_and_priority(self):
        vehicle = self.repo.find(Vehicle, 'L 1002 BB')
        self.assertIn('aki lemah', self.service.advise(vehicle, ['sulit starter', 'lampu redup'])[0]['cause'])
        self.order('O1')
        self.order('O2', 'L 1001 AA', priority='Darurat')
        with self.assertRaises(ValueError): self.service.start('O1')
        self.service.start('O2')

if __name__ == '__main__':
    unittest.main()
