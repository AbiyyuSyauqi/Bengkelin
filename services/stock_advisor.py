from math import ceil
from datetime import datetime, timedelta
from models.part import Part
from models.service_order import ServiceOrder

class StockAdvisor:
    def __init__(self, repository, clock=datetime.now):
        self.repository = repository
        self.clock = clock

    def recommendations(self, days=30, lead_days=7):
        if days <= 0 or lead_days < 0:
            raise ValueError('Periode tidak valid.')
        now = self.clock()
        start = now - timedelta(days=days)
        usage = {}
        for order in self.repository.query(ServiceOrder):
            if order.slot and start <= order.slot[0] <= now and order.status != 'Antrean':
                for part in order.usages:
                    usage[part.part_id] = usage.get(part.part_id, 0) + part.qty
        results = []
        for part in self.repository.query(Part):
            used = usage.get(part.part_id, 0)
            daily = used / days
            target = part.min_stock + ceil(daily * lead_days)
            quantity = max(0, target - part.stock)
            results.append(dict(part=part, used=used, daily=daily, target=target, quantity=quantity, coverage=part.stock/daily if daily else None))
        return sorted(results, key=lambda x: (-x['quantity'], x['part'].part_id))
