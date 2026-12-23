from datetime import date, datetime, time, timedelta
from random import Random

from cli import build_services
from database.repository import Repository
from models.customer import Customer, RegularCustomer, VIPCustomer
from models.mechanic import Mechanic
from models.part import Part
from models.payment import Payment
from models.service_order import ServiceOrder
from models.service_package import ServicePackage
from models.vehicle import Car, Motorcycle, Vehicle


CUSTOMERS = (
    'Arif Pratama', 'Nadia Putri', 'Rizky Mahendra', 'Sinta Ayu', 'Dimas Saputra',
    'Rina Kurnia', 'Budi Santoso', 'Farah Lestari', 'Rizal Akbar', 'Aulia Rahman',
    'Niken Saraswati', 'Bagas Ramadhan', 'Wulan Qonita', 'Agung Wibowo', 'Sari Puspita',
    'Hanif Maulana', 'Yuni Amalia', 'Dewi Kartika', 'Fikri Hidayat', 'Melati Anjani',
    'Joko Susilo', 'Fara Azzahra', 'Salman Ridwan', 'Dian Nirmala', 'Tegar Prakoso',
    'Bella Anggraeni', 'Rendra Setiawan', 'Nisa Maharani', 'Wahyu Nugraha', 'Putri Permata',
    'Rudi Hartono', 'Andre Wicaksono', 'Laila Fitri', 'Kevin Wijaya', 'Dita Nuraini',
    'Galih Baskara', 'Ayunda Larasati', 'Naufal Pradana', 'Mei Kartini', 'Lukman Hakim',
)

MECHANICS = (
    ('M01', ['mesin'], True, 'Bayu'),
    ('M02', ['mesin', 'kelistrikan'], True, 'Raka'),
    ('M03', ['rem'], True, 'Fajar'),
    ('M04', ['rem', 'suspensi'], True, 'Ardi'),
    ('M05', ['suspensi'], True, 'Yusuf'),
    ('M06', ['kelistrikan'], True, 'Tio'),
    ('M07', ['ac'], True, 'Bima'),
    ('M08', ['roda'], True, 'Hendra'),
    ('M09', ['mesin', 'rem'], False, 'Andre'),
)

PACKAGES = (
    ('SERVIS', 100000, 40, 'mesin', 'Servis berkala'),
    ('REM', 80000, 30, 'rem', 'Perawatan rem'),
    ('LISTRIK', 70000, 28, 'kelistrikan', 'Pemeriksaan kelistrikan'),
    ('SUSPENSI', 120000, 35, 'suspensi', 'Pemeriksaan suspensi'),
    ('GANTI-OLI', 55000, 22, 'mesin', 'Penggantian oli'),
    ('TUNE', 145000, 50, 'mesin', 'Tune-up mesin'),
    ('AC', 125000, 42, 'ac', 'Servis AC'),
    ('BAN', 90000, 32, 'roda', 'Balancing dan rotasi ban'),
    ('REM-CEK', 50000, 24, 'rem', 'Pemeriksaan sistem rem'),
    ('STARTER', 95000, 38, 'kelistrikan', 'Pemeriksaan sistem starter'),
    ('GANTI-RANTAI', 55000, 42, 'mesin', 'Penggantian rantai dan sproket'),
)

PARTS = (
    ('OLI', 65, 65000, 12, 'Oli mesin mineral', 'OLI'),
    ('OLI-SYN', 50, 110000, 8, 'Oli mesin sintetis', 'OLI'),
    ('FILTER', 52, 42000, 7, 'Filter udara', 'FILTER'),
    ('FILTER-OLI', 42, 48000, 6, 'Filter oli', 'FILTER'),
    ('REM', 46, 95000, 8, 'Kampas rem', 'REM'),
    ('CAIRAN-REM', 35, 45000, 5, 'Minyak rem DOT 4', 'REM'),
    ('AKI-01', 34, 345000, 4, 'Aki kendaraan', 'LAINNYA'),
    ('BUSI', 64, 35000, 8, 'Busi', 'LAINNYA'),
    ('KABEL-AKI', 24, 55000, 4, 'Kabel aki', 'LAINNYA'),
    ('FILTER-KABIN', 27, 68000, 5, 'Filter kabin', 'FILTER'),
    ('FREON', 35, 120000, 5, 'Refrigeran AC', 'LAINNYA'),
    ('BUSHING', 43, 78000, 5, 'Bushing suspensi', 'LAINNYA'),
    ('VALVE-BAN', 65, 15000, 6, 'Pentil ban', 'LAINNYA'),
    ('RANTAI-KIT', 25, 240000, 4, 'Set rantai dan sproket', 'LAINNYA'),
    ('COOLANT', 28, 53000, 5, 'Cairan radiator', 'LAINNYA'),
    ('LAMPU-H4', 2, 68000, 4, 'Bohlam H4', 'LAINNYA'),
    ('WIPER-22', 1, 75000, 3, 'Wiper 22 inci', 'LAINNYA'),
    ('BAN-16', 0, 675000, 4, 'Ban ring 16', 'LAINNYA'),
)

CASES = {
    'servis rutin': ('SERVIS', {'OLI': 1, 'FILTER': 1}, 'Servis rutin dan pemeriksaan filter udara.'),
    'servis lengkap': ('SERVIS', {'OLI-SYN': 1, 'FILTER-OLI': 1}, 'Servis berkala dan ganti filter oli.'),
    'oli mineral': ('GANTI-OLI', {'OLI': 1}, 'Ganti oli setelah perjalanan antarkota.'),
    'oli sintetis': ('GANTI-OLI', {'OLI-SYN': 1}, 'Penggantian oli sesuai jadwal kilometer.'),
    'kampas rem': ('REM', {'REM': 1, 'CAIRAN-REM': 1}, 'Rem berdecit dan pedal terasa kurang responsif.'),
    'periksa rem': ('REM-CEK', {}, 'Pedal rem terasa bergetar saat kecepatan rendah.'),
    'tune-up': ('TUNE', {'BUSI': 2, 'FILTER': 1}, 'Putaran mesin tidak stabil saat langsam.'),
    'pendingin': ('TUNE', {'COOLANT': 1}, 'Suhu mesin cepat naik saat macet.'),
    'aki': ('LISTRIK', {'AKI-01': 1}, 'Starter berat dan lampu utama redup.'),
    'starter': ('STARTER', {'KABEL-AKI': 1}, 'Starter sesekali gagal walau indikator menyala.'),
    'suspensi': ('SUSPENSI', {'BUSHING': 2}, 'Bunyi dari roda depan saat melewati polisi tidur.'),
    'ac': ('AC', {'FREON': 1, 'FILTER-KABIN': 1}, 'AC kurang dingin saat mobil berhenti.'),
    'ban': ('BAN', {'VALVE-BAN': 2}, 'Setir bergetar dan tekanan ban sering turun.'),
    'rantai': ('GANTI-RANTAI', {'RANTAI-KIT': 1}, 'Rantai berisik saat motor berakselerasi.'),
}

TODAY_ORDERS = (
    (time(8, 4), 'aki', 'Lunas', 'Normal'),
    (time(8, 12), 'oli sintetis', 'Lunas', 'Normal'),
    (time(8, 20), 'kampas rem', 'Selesai', 'Tinggi'),
    (time(8, 26), 'ac', 'Selesai', 'Normal'),
    (time(8, 45), 'periksa rem', 'Selesai', 'Normal'),
    (time(9, 7), 'ban', 'Antrean', 'Normal'),
    (time(9, 11), 'servis rutin', 'Dikerjakan', 'Normal'),
    (time(9, 16), 'starter', 'Dikerjakan', 'Tinggi'),
    (time(9, 23), 'ban', 'Antrean', 'Darurat'),
    (time(9, 31), 'ac', 'Dikerjakan', 'Normal'),
    (time(9, 35), 'rantai', 'Antrean', 'Normal'),
    (time(9, 40), 'suspensi', 'Dikerjakan', 'Tinggi'),
    (time(9, 44), 'pendingin', 'Antrean', 'Tinggi'),
    (time(9, 49), 'ac', 'Antrean', 'Normal'),
    (time(9, 52), 'starter', 'Antrean', 'Normal'),
    (time(9, 56), 'ban', 'Antrean', 'Tinggi'),
)


def master_data():
    customers = [
        (VIPCustomer if i in (2, 4) or i % 6 == 0 else RegularCustomer)(
            f'C{i:02}', name, f'08100000{i:04}'
        )
        for i, name in enumerate(CUSTOMERS, 1)
    ]
    vehicles = [
        Motorcycle('L 1001 AA', 10000, 'C01'),
        Car('L 1002 BB', 20000, 'C02'),
        Car('L 1820 CT', 33000, 'C03'),
        Motorcycle('L 2601 DS', 8000, 'C04'),
        Car('L 5110 EA', 45000, 'C05'),
    ]
    for i in range(5, 48):
        vehicle_type = Motorcycle if i % 3 == 0 else Car
        prefix = ('L', 'W', 'S')[i % 3]
        suffix = chr(65 + i % 26) + chr(65 + (i * 7) % 26)
        owner = customers[(i - 5) % (len(customers) - 5) + 5]
        vehicles.append(vehicle_type(f'{prefix} {3200 + 67 * i} {suffix}', 7200 + (617 * i) % 40000,
                                     owner.customer_id))
    return (
        customers, vehicles,
        [Mechanic(*row) for row in MECHANICS],
        [ServicePackage(*row) for row in PACKAGES],
        [Part(*row) for row in PARTS],
    )


def seed_orders(repository, vehicles, today):
    random = Random(762)
    now = datetime.combine(today, time(8))
    service, _ = build_services(repository, lambda: now)
    serial = 0

    def create(vehicle, case, priority='Normal', mileage=None):
        nonlocal serial
        serial += 1
        package, parts, notes = case
        return service.create_order({
            'order_id': f'SRV-{serial:04}', 'plate': vehicle.plate, 'package_id': package,
            'parts': parts, 'notes': notes, 'priority': priority,
            'odometer': vehicle.odometer if mileage is None else mileage,
        })

    def close(order, paid=True):
        nonlocal now
        now += timedelta(minutes=order.minutes)
        service.complete(order.order_id)
        if paid:
            now += timedelta(minutes=random.randint(2, 7))
            method = random.choices(('Tunai', 'Transfer', 'QRIS'), weights=(4, 2, 5))[0]
            service.pay(order.order_id, Payment(f'PAY-{order.order_id}', order.total, method, now))

    odometers = {vehicle.plate: vehicle.odometer for vehicle in vehicles}
    slots = (time(8, 8), time(9, 43), time(11, 20), time(13, 10), time(15, 8))
    for days_ago in range(36, 0, -1):
        day = today - timedelta(days=days_ago)
        count = random.choices((2, 3, 4, 5), weights=(2, 5, 6, 2))[0]
        for slot, vehicle in zip(slots, random.sample(vehicles, count)):
            now = datetime.combine(day, slot) + timedelta(minutes=random.randint(0, 8))
            suitable = [
                case for case in CASES.values()
                if (case[0] != 'GANTI-RANTAI' or isinstance(vehicle, Motorcycle))
                and (case[0] not in ('AC', 'BAN') or isinstance(vehicle, Car))
            ]
            odometers[vehicle.plate] += random.randint(80, 420)
            priority = random.choices(('Normal', 'Tinggi', 'Darurat'), weights=(16, 3, 1))[0]
            order = create(vehicle, random.choice(suitable), priority, odometers[vehicle.plate])
            service.start(order.order_id)
            close(order)

    now = datetime.combine(today, time(8))
    for vehicle in vehicles[:10]:
        advance = (3000 if isinstance(vehicle, Motorcycle) else 9500) + random.randint(-300, 900)
        odometers[vehicle.plate] += advance
        service.update_odometer(vehicle.plate, odometers[vehicle.plate])

    cars = [vehicle for vehicle in vehicles if isinstance(vehicle, Car)]
    motorcycles = [vehicle for vehicle in vehicles if isinstance(vehicle, Motorcycle)]
    reserved = {vehicles[0].plate, vehicles[1].plate}
    for start, kind, status, priority in TODAY_ORDERS:
        case = CASES[kind]
        candidates = motorcycles if kind == 'rantai' else cars
        vehicle = random.choice([candidate for candidate in candidates if candidate.plate not in reserved])
        reserved.add(vehicle.plate)
        now = datetime.combine(today, start)
        order = create(vehicle, case, priority, odometers[vehicle.plate])
        if status == 'Antrean':
            continue
        service.start(order.order_id)
        if status != 'Dikerjakan':
            close(order, paid=status == 'Lunas')


def populate(repository, history=False):
    if repository.query(Customer):
        return

    today = date.today()
    master = master_data()
    sample = Repository(':memory:')
    try:
        with sample.transaction():
            for group, identifier in zip(master, ('customer_id', 'plate', 'mechanic_id', 'package_id', 'part_id')):
                for entity in group:
                    sample.save(entity)
                    sample.log('MASTER', getattr(entity, identifier), 'Data master ditambahkan',
                               datetime.combine(today - timedelta(days=41), time(8)))
        if history:
            seed_orders(sample, master[1], today)

        with repository.transaction():
            if repository.query(Customer):
                return
            for entity_type in (Customer, Vehicle, Mechanic, ServicePackage, Part, ServiceOrder):
                for entity in sample.query(entity_type):
                    repository.save(entity)
            for event in sorted(sample.activity(), key=lambda item: (item['created_at'], item['id'])):
                repository.log(event['event_type'], event['entity_id'], event['description'],
                               datetime.fromisoformat(event['created_at']))
    finally:
        sample.close()
