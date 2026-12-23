import csv
from pathlib import Path
from collections import Counter
from datetime import date
from models.service_order import ServiceOrder
from models.part import Part
from models.vehicle import Vehicle

class ReportService:
    def __init__(self, repository, output_dir='output', predictor=None):
        self.__repository=repository
        self.__output_dir=Path(output_dir)
        self.__predictor=predictor

    def __period(self, period):
        if period is None:
            return date.min,date.max
        start,end=(date.fromisoformat(x) if isinstance(x,str) else x for x in period)
        if start>end:
            raise ValueError('Rentang tanggal tidak valid.')
        return start,end

    def summarize(self, period=None):
        start,end=self.__period(period)
        orders=self.__repository.query(ServiceOrder)
        def in_period(value):
            return value is not None and start <= value.date() <= end
        selected=[o for o in orders if in_period(o.created_at)]
        finished=[o for o in orders if in_period(o.completed_at)]
        paid=[o for o in orders if o.payment and in_period(o.payment.paid_at) and o.status=='Lunas']
        consumed=[o for o in orders if o.slot and o.status!='Antrean' and in_period(o.slot[0])]
        parts=Counter()
        for order in consumed:
            parts.update({u.part_id: u.qty for u in order.usages})
        mechanics=Counter(o.mechanic.mechanic_id for o in finished if o.mechanic)
        maintenance=Counter()
        if self.__predictor:
            for vehicle in self.__repository.query(Vehicle):
                for item in self.__predictor.predict(vehicle,orders): maintenance[item['status']]+=1
        return {'maintenance_status_current':dict(maintenance),'transactions':len(selected),'status':dict(Counter(o.status for o in selected)),'revenue':sum(o.payment.amount for o in paid),'paid_orders':len(paid),'parts_used':dict(parts),'mechanic_completed':dict(mechanics),'low_stock':[p.part_id for p in self.__repository.query(Part) if p.low_stock()]}

    def export_csv(self, period=None):
        self.__output_dir.mkdir(parents=True,exist_ok=True)
        report=self.summarize(period)
        path=self.__output_dir/'laporan_operasional.csv'
        with path.open('w',encoding='utf-8-sig',newline='') as file:
            writer=csv.writer(file)
            writer.writerow(['Kategori','Item','Nilai'])
            for key,value in report.items():
                if isinstance(value,dict): writer.writerows((key,k,v) for k,v in sorted(value.items()))
                elif isinstance(value,list): writer.writerows((key,v,1) for v in value)
                else: writer.writerow((key,'total',value))
        return str(path)

    def export_receipt(self, order_id):
        order=self.__repository.find(ServiceOrder,order_id)
        if not order or order.status!='Lunas':
            raise ValueError('Struk hanya tersedia untuk order Lunas.')
        self.__output_dir.mkdir(parents=True,exist_ok=True)
        path=self.__output_dir/('struk_'+''.join(c if c.isalnum() or c in '-_' else '_' for c in order_id)+'.txt')
        body=f'BENGKELIN\nOrder: {order_id}\nPlat: {order.vehicle.plate}\nJasa: Rp{order.labor:,}\n'
        body+=''.join(f'{p.part_id} x{p.qty}: Rp{p.subtotal():,}\n' for p in order.usages)
        body+=f'Diskon: {order.discount:.0%}\n'+order.payment.receipt()
        path.write_text(body,encoding='utf-8')
        return str(path)
