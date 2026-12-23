import argparse
import sqlite3
from datetime import datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from models.customer import Customer, RegularCustomer, VIPCustomer
from models.vehicle import Vehicle, Car, Motorcycle
from models.mechanic import Mechanic
from models.service_package import ServicePackage
from models.part import Part
from models.service_order import ServiceOrder
from models.payment import Payment
from database.repository import Repository
from services.scheduler import Scheduler
from services.diagnosis_engine import DiagnosisEngine
from services.maintenance_predictor import MaintenancePredictor
from services.workshop_service import WorkshopService
from services.report_service import ReportService

ROOT = Path(__file__).resolve().parent

def build_services(repo, clock=datetime.now, output_dir=ROOT / 'output'):
    predictor = MaintenancePredictor(lambda: clock().date())
    return WorkshopService(repo, Scheduler(clock), DiagnosisEngine(), predictor, clock), ReportService(repo, output_dir, predictor)

def seed(repo):
    data = [RegularCustomer('C01', 'Pelanggan Reguler', '081000000001'),
            VIPCustomer('C02', 'Pelanggan VIP', '081000000002'),
            Motorcycle('L 1001 AA', 10000, 'C01'), Car('L 1002 BB', 20000, 'C02'),
            Mechanic('M01', ['mesin', 'rem']), Mechanic('M02', ['mesin', 'kelistrikan']),
            ServicePackage('SERVIS', 100000, 40, 'mesin'), ServicePackage('REM', 80000, 30, 'rem'),
            ServicePackage('LISTRIK', 70000, 30, 'kelistrikan'),
            Part('OLI', 5, 50000, 2), Part('FILTER', 5, 35000, 2), Part('REM', 4, 75000, 1)]
    for entity in data:
        try:
            repo.register(entity)
        except ValueError:
            pass

def show_order(order):
    mechanic = order.mechanic.mechanic_id if order.mechanic else '-'
    print(f'{order.order_id} | {order.vehicle.plate} | {order.status} | Rp{order.total:,} | {order.minutes} menit | Mekanik: {mechanic}')

def show_advice(items):
    for item in items:
        if item['type'] == 'diagnosis':
            print(f"Diagnosis: {item['cause']}\n  {item['recommendation']}")
        else:
            print(f"{item['part_id']}: {item['status']} (target km: {item['due_km'] or '-'}, tanggal: {item['due_date'] or '-'})")

def master(repo, service):
    print('1. Pelanggan\n2. Kendaraan\n3. Mekanik\n4. Paket servis\n5. Suku cadang\n6. Restok\n7. Kilometer\n8. Lihat data\n9. Status mekanik')
    choice = input('Pilihan: ')
    if choice == '1':
        vip = {'R': False, 'V': True}[input('Reguler/VIP (R/V): ').upper()]
        customer = repo.register_customer(input('Nama: '), input('Telepon: '), vip=vip)
        print(f'ID pelanggan: {customer.customer_id}')
    elif choice == '2':
        cls = {'mobil': Car, 'motor': Motorcycle}[input('Mobil/Motor: ').lower()]
        repo.register(cls(input('Plat: '), int(input('Kilometer: ')), input('ID pelanggan: ')))
    elif choice == '3': repo.register(Mechanic(input('ID: '), input('Keahlian (koma): ').split(',')))
    elif choice == '4': repo.register(ServicePackage(input('ID: '), int(input('Biaya: ')), int(input('Menit: ')), input('Keahlian: ')))
    elif choice == '5': repo.register(Part(input('ID: '), int(input('Stok: ')), int(input('Harga: ')), int(input('Stok minimum: '))))
    elif choice in ('6', '9'):
        cls = Part if choice == '6' else Mechanic
        item = repo.find(cls, input('ID: '))
        if not item: raise ValueError('Data tidak ditemukan.')
        if choice == '6': item.restock(int(input('Jumlah: ')))
        else: item.set_active({'y': True, 'n': False}[input('Aktif (y/n): ').lower()])
        repo.save(item)
    elif choice == '7': service.update_odometer(input('Plat: '), int(input('Kilometer: ')))
    elif choice == '8':
        for cls, fields in [(Customer, ('customer_id','name')), (Vehicle, ('plate','odometer')), (Mechanic, ('mechanic_id','skills')), (ServicePackage, ('package_id','base_price')), (Part, ('part_id','stock','price'))]:
            for item in repo.query(cls): print(cls.__name__, *(getattr(item, f) for f in fields))
    else: raise ValueError('Pilihan tidak valid.')

def run(repo):
    service, report = build_services(repo)
    while True:
        print('\nBengkelin\n1. Data master\n2. Diagnosis dan perawatan\n3. Buat order\n4. Daftar order\n5. Mulai servis\n6. Selesaikan servis\n7. Pembayaran\n8. Riwayat kendaraan\n9. Laporan\n10. Stok menipis\n11. Data contoh\n0. Keluar')
        try:
            choice = input('Pilihan: ').strip()
            if choice == '0': return
            if choice == '1': master(repo, service)
            elif choice == '2':
                vehicle = repo.find(Vehicle, ' '.join(input('Plat: ').upper().split()))
                if not vehicle: raise ValueError('Kendaraan tidak ditemukan.')
                show_advice(service.advise(vehicle, input('Gejala (koma): ').split(',')))
            elif choice == '3':
                data = dict(plate=input('Plat: '), package_id=input('ID paket: '), odometer=int(input('Kilometer: ')), priority=input('Prioritas (Normal/Tinggi/Darurat): ').title() or 'Normal', parts={})
                for item in input('Part:jumlah (koma, opsional): ').split(','):
                    if item.strip():
                        key, qty = item.split(':'); key = key.strip()
                        data['parts'][key] = data['parts'].get(key, 0) + int(qty)
                show_order(service.create_order(data))
            elif choice in ('4', '8'):
                orders = repo.query(ServiceOrder) if choice == '4' else service.history(input('Plat: '))
                for order in orders: show_order(order)
            elif choice in ('5', '6'):
                action = service.start if choice == '5' else service.complete
                action(input('ID order: '))
                print('Status servis diperbarui.')
            elif choice == '7':
                key = input('ID order: ')
                service.pay(key, Payment(uuid4().hex, int(input('Jumlah bayar: ')), input('Metode (Tunai/Transfer/QRIS): ')))
                print('Struk:', report.export_receipt(key))
            elif choice == '9':
                for label, value in report.summarize().items(): print(f'{label.replace("_", " ").capitalize()}: {value}')
                print('CSV:', report.export_csv())
            elif choice == '10':
                for part in service.low_stock(): print(part.part_id, part.stock)
            elif choice == '11': seed(repo); print('Data contoh tersedia.')
            else: print('Pilihan tidak valid.')
        except (ValueError, KeyError, sqlite3.IntegrityError, OSError) as error: print('Gagal:', error)
        except (EOFError, KeyboardInterrupt): return

def demo():
    with TemporaryDirectory() as folder:
        repo = Repository(Path(folder) / 'demo.db')
        try:
            seed(repo)
            current = [datetime.combine(datetime.now().date(), time(9))]
            service, report = build_services(repo, lambda: current[0], ROOT / 'output' / 'demo')
            vehicle = repo.find(Vehicle, 'L 1002 BB')
            print('Bengkelin'); show_advice(service.advise(vehicle, ['sulit starter', 'lampu redup']))
            order = service.create_order(dict(order_id='DEMO01', plate=vehicle.plate, package_id='SERVIS', parts={'OLI': 2}))
            service.start(order.order_id); current[0] += timedelta(minutes=order.minutes)
            service.complete(order.order_id); service.pay(order.order_id, Payment('PAY01', order.total, 'QRIS', current[0]))
            show_order(repo.find(ServiceOrder, order.order_id)); print('Struk:', report.export_receipt(order.order_id))
            service.update_odometer(vehicle.plate, 30000)
            show_advice(service.advise(vehicle, []))
            print(f"Pendapatan: Rp{report.summarize()['revenue']:,}")
            print('CSV:', report.export_csv())
        finally: repo.close()
