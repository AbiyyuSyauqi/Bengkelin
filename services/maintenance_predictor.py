from datetime import date, timedelta


class MaintenancePredictor:
    WARNING_DAYS = 14
    WARNING_PERCENT = 10
    __intervals = {
        'Car': {'OLI': (10000, 180), 'FILTER': (15000, 365), 'REM': (20000, 365)},
        'Motorcycle': {'OLI': (3000, 90), 'FILTER': (10000, 180), 'REM': (12000, 365)},
    }

    def __init__(self, today=date.today):
        self.__today=today

    @classmethod
    def planned_targets(cls, vehicle, odometer, parts):
        categories = {part.category or part.part_id for part in parts}
        return {
            category: (odometer + km, days)
            for category, (km, days) in cls.__intervals[type(vehicle).__name__].items()
            if category in categories
        }

    @classmethod
    def __status(cls, km, days, interval):
        if km <= 0 and days <= 0:
            return 'Jatuh tempo', 'Km dan tanggal tercapai'
        if days <= 0:
            return 'Jatuh tempo', 'Hari ini' if days == 0 else f'Lewat {-days} hari'
        if km <= 0:
            distance = f'{-km:,}'.replace(',', '.')
            return 'Jatuh tempo', 'Target km tercapai' if km == 0 else f'Lewat {distance} km'
        near_km = km * 100 <= interval * cls.WARNING_PERCENT
        near_date = days <= cls.WARNING_DAYS
        if near_km and near_date:
            return 'Mendekati', 'Km dan tanggal dekat'
        if near_date:
            return 'Mendekati', f'Sisa {days} hari'
        if near_km:
            return 'Mendekati', f'Sisa {km:,} km'.replace(',', '.')
        return 'Belum jatuh tempo', 'Masih dalam interval'

    def predict(self, vehicle, history):
        today = self.__today()
        completed = [
            order for order in history if order.vehicle.plate == vehicle.plate
            and order.status in ('Selesai', 'Lunas')
            and order.completed_at and order.completed_at.date() <= today
        ]
        output = []
        for part_id, (km_interval, days_interval) in self.__intervals[type(vehicle).__name__].items():
            matched = [
                order for order in completed
                if any((part.category or part.part_id) == part_id for part in order.usages)
            ]
            if not matched:
                output.append(dict(part_id=part_id, status='Data belum cukup', reason='Belum ada riwayat',
                                   due_km=None, due_date=None, remaining_km=None, remaining_days=None))
                continue
            last = max(matched, key=lambda order: (order.completed_at, order.odometer, order.order_id))
            due_km = last.odometer + km_interval
            due_date = last.completed_at.date() + timedelta(days=days_interval)
            remaining_km = due_km - vehicle.odometer
            remaining_days = (due_date - today).days
            status, reason = self.__status(remaining_km, remaining_days, km_interval)
            output.append(dict(part_id=part_id, status=status, reason=reason, due_km=due_km,
                               last_order=last.order_id, last_km=last.odometer, last_date=last.completed_at.date().isoformat(),
                               km_interval=km_interval, days_interval=days_interval,
                               due_date=due_date.isoformat(), remaining_km=remaining_km, remaining_days=remaining_days))
        return output
