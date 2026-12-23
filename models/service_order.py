from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from models.part import PartUsage

class ServiceOrder:
    STATUSES = ('Antrean', 'Dikerjakan', 'Selesai', 'Lunas')
    PRIORITIES = ('Normal', 'Tinggi', 'Darurat')

    def __init__(self, order_id, vehicle, package, customer, odometer=None, priority='Normal', created_at=None):
        if not order_id or vehicle.customer_id != customer.customer_id or priority not in self.PRIORITIES:
            raise ValueError('Data order tidak valid.')
        self.order_id, self.vehicle, self.package, self.customer = order_id, vehicle, package, customer
        self.odometer = vehicle.odometer if odometer is None else odometer
        if type(self.odometer) is not int or self.odometer < 0:
            raise ValueError('Kilometer tidak valid.')
        self.priority = priority
        self.notes = ""
        self.created_at = created_at or datetime.now()
        self.__status = 'Antrean'
        self.__usages = []
        self.mechanic = self.slot = self.payment = self.completed_at = None
        self.labor, self.minutes = package.quote(vehicle)
        self.discount = customer.discount_rate()
        self.customer_tier = customer.tier

    @property
    def status(self): return self.__status

    @property
    def usages(self): return tuple(self.__usages)

    @property
    def total(self): return self.calculate_total()

    def add_part(self, usage):
        if self.status != 'Antrean' or not isinstance(usage, PartUsage):
            raise ValueError('Rincian hanya dapat ditambahkan saat Antrean.')
        if any(p.part_id == usage.part_id for p in self.usages):
            raise ValueError('Suku cadang duplikat.')
        self.__usages.append(usage)

    def revise(self, priority, notes, usages):
        if self.status != 'Antrean':
            raise ValueError('Hanya order yang masih dalam antrean yang dapat diubah.')
        if priority not in self.PRIORITIES:
            raise ValueError('Prioritas tidak valid.')
        if len({item.part_id for item in usages}) != len(usages):
            raise ValueError('Suku cadang duplikat.')
        self.priority = priority
        self.notes = notes.strip()
        self.__usages = list(usages)

    def calculate_total(self):
        gross = self.labor + sum(p.subtotal() for p in self.usages)
        return int((Decimal(gross) * (1 - Decimal(str(self.discount)))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    def allocate(self, mechanic, slot):
        if self.status != 'Antrean' or not mechanic.can_handle(self.package.skill) or slot[0] >= slot[1]:
            raise ValueError('Alokasi mekanik tidak valid.')
        self.mechanic, self.slot = mechanic, slot

    def transition(self, status):
        idx = self.STATUSES.index(self.status)
        if idx == 3 or status != self.STATUSES[idx + 1]:
            raise ValueError('Urutan status tidak valid.')
        requirements = {
            'Dikerjakan': self.mechanic is not None and self.slot is not None,
            'Selesai': self.completed_at is not None,
            'Lunas': self.payment is not None and self.payment.validate(self.total)
        }
        if not requirements[status]:
            raise ValueError('Syarat perubahan status belum terpenuhi.')
        self.__status = status

    def finish(self, completed_at):
        if self.status != 'Dikerjakan' or completed_at < self.slot[0]:
            raise ValueError('Servis belum dimulai atau waktu selesai tidak valid.')
        self.completed_at = completed_at
        self.transition('Selesai')

    def settle(self, payment):
        if self.status != 'Selesai' or self.payment or not payment.validate(self.total) or payment.paid_at < self.completed_at:
            raise ValueError('Pembayaran tidak valid atau order belum selesai/sudah lunas.')
        self.payment = payment
        self.transition('Lunas')

    @classmethod
    def restore(cls, vehicle, package, customer, row, usages, mechanic, payment):
        order = cls(row['id'], vehicle, package, customer, row['odometer'], row['priority'], datetime.fromisoformat(row['created_at']))
        order.labor, order.minutes, order.discount = row['labor'], row['minutes'], row['discount']
        if 'customer_tier' in row.keys():
            order.customer_tier = row['customer_tier']
        order.__usages = list(usages)
        order.notes = row['notes']
        order.__status = row['status']
        order.mechanic, order.payment = mechanic, payment
        if row['slot_start']:
            order.slot = tuple(datetime.fromisoformat(row[k]) for k in ('slot_start', 'slot_end'))
        if row['completed_at']:
            order.completed_at = datetime.fromisoformat(row['completed_at'])
        if order.total != row['total']:
            raise ValueError('Total historis tidak konsisten.')
        return order
