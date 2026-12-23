from datetime import datetime
from uuid import uuid4
from models.customer import Customer
from models.vehicle import Vehicle
from models.part import Part, PartUsage
from models.service_order import ServiceOrder
from models.service_package import ServicePackage
from models.mechanic import Mechanic
from models.payment import Payment

class WorkshopService:
    def __init__(self, repository, scheduler, diagnosis, predictor, clock=datetime.now):
        self.__repository=repository
        self.__scheduler=scheduler
        self.__diagnosis=diagnosis
        self.__predictor=predictor
        self.__clock=clock

    def __require(self, entity_type, id):
        entity=self.__repository.find(entity_type,id)
        if entity is None:
            raise ValueError(f'{entity_type.__name__} {id} tidak ditemukan.')
        return entity

    def update_odometer(self, plate, km):
        with self.__repository.transaction():
            v=self.__require(Vehicle,' '.join(plate.upper().split()))
            v.update_odometer(km)
            self.__repository.save(v)
            self.__repository.log('VEHICLE',v.plate,f'Kilometer diperbarui: {km}',self.__clock())

    def __prepare_order(self, data):
        vehicle=self.__require(Vehicle,' '.join(data['plate'].upper().split()))
        customer=self.__require(Customer,vehicle.customer_id)
        package=self.__require(ServicePackage,data['package_id'])
        order_id=data.get('order_id') or uuid4().hex[:12].upper()
        if self.__repository.find(ServiceOrder,order_id):
            raise ValueError('ID order sudah ada.')
        vehicle.update_odometer(data.get('odometer',vehicle.odometer))
        order=ServiceOrder(order_id,vehicle,package,customer,priority=data.get('priority','Normal'),created_at=self.__clock())
        for usage in self.__parts(data.get('parts', {})):
            order.add_part(usage)
        order.notes = str(data.get('notes','')).strip()
        return order

    def __parts(self, quantities, previous=()):
        existing = {item.part_id: item for item in previous}
        usages = []
        for part_id, qty in quantities.items():
            part = self.__require(Part, part_id)
            if type(qty) is not int or not 0 < qty <= part.stock:
                raise ValueError(f'Stok {part.name} tersisa {part.stock}. Periksa jumlah atau restok.')
            old = existing.get(part_id)
            usages.append(PartUsage(part_id, qty, old.unit_price if old else part.price,
                                    old.category if old else part.category))
        return usages

    def quote_revision(self, order_id, priority, notes, parts):
        order = self.__require(ServiceOrder, order_id)
        order.revise(priority, notes, self.__parts(parts, order.usages))
        return order

    def revise_order(self, order_id, priority, notes, parts):
        with self.__repository.transaction():
            order = self.quote_revision(order_id, priority, notes, parts)
            self.__repository.save(order)
            self.__repository.log('ORDER', order_id, 'Order dalam antrean diperbarui', self.__clock())
            return order

    def quote(self, data):
        return self.__prepare_order(data)

    def create_order(self, data):
        with self.__repository.transaction():
            order=self.__prepare_order(data)
            self.__repository.save(order.vehicle)
            self.__repository.save(order)
            self.__repository.log('ORDER',order.order_id,'Order dibuat',order.created_at)
            return order

    def __plan(self, order):
        return self.__scheduler.plan(order, self.__repository.query(Mechanic), self.__repository.query(ServiceOrder))

    def plan_start(self, order_id):
        return self.__plan(self.__require(ServiceOrder, order_id))

    def start(self, order_id):
        with self.__repository.transaction():
            order=self.__require(ServiceOrder,order_id)
            if order.status!='Antrean':
                raise ValueError('Order tidak berada pada Antrean.')
            plan = self.__plan(order)
            if plan.mechanic is None:
                raise ValueError(plan.message)
            mechanic, slot = plan.mechanic, plan.slot
            for usage in order.usages:
                part=self.__require(Part,usage.part_id)
                part.deduct(usage.qty)
                self.__repository.save(part)
                self.__repository.log('STOCK',part.part_id,f'-{usage.qty} unit untuk order {order_id}',self.__clock())
            order.allocate(mechanic,slot)
            order.transition('Dikerjakan')
            self.__repository.save(order)
            self.__repository.log('ORDER',order_id,f'Servis dimulai: {mechanic.name}',self.__clock())

    def complete(self, order_id):
        with self.__repository.transaction():
            order=self.__require(ServiceOrder,order_id)
            order.finish(self.__clock())
            self.__repository.save(order)
            self.__repository.log('ORDER',order_id,'Servis selesai',self.__clock())

    def pay(self, order_id, payment):
        with self.__repository.transaction():
            order=self.__require(ServiceOrder,order_id)
            if not isinstance(payment,Payment) or self.__repository.find(Payment,payment.payment_id):
                raise ValueError('Pembayaran tidak valid atau ID pembayaran duplikat.')
            if payment.paid_at>self.__clock():
                raise ValueError('Waktu pembayaran tidak boleh di masa depan.')
            order.settle(payment)
            self.__repository.save(order)
            self.__repository.log('ORDER',order_id,f'Pembayaran {payment.method}: {payment.amount}',self.__clock())

    def advise(self, vehicle, symptoms):
        current=self.__require(Vehicle,vehicle.plate)
        history=self.__repository.query(ServiceOrder,{'plate':current.plate})
        return [{'type':'diagnosis',**item} for item in self.__diagnosis.diagnose(current,symptoms)]+[{'type':'maintenance',**item} for item in self.__predictor.predict(current,history)]

    def low_stock(self):
        return [p for p in self.__repository.query(Part) if p.low_stock()]

    def history(self, plate):
        vehicle=self.__require(Vehicle,' '.join(plate.upper().split()))
        return sorted(self.__repository.query(ServiceOrder,{'plate':vehicle.plate}),key=lambda o:o.created_at)
