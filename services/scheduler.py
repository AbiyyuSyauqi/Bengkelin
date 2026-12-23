from dataclasses import dataclass
from datetime import datetime, time, timedelta

from models.mechanic import Mechanic
from models.service_order import ServiceOrder


@dataclass(frozen=True)
class Schedule:
    mechanic: Mechanic | None = None
    slot: tuple[datetime, datetime] | None = None
    message: str = ''
    related: tuple[ServiceOrder, ...] = ()
    manage_mechanics: bool = False


class Scheduler:
    def __init__(self, clock=datetime.now, opening=time(8), closing=time(17)):
        self.__clock = clock
        self.__opening = opening
        self.__closing = closing

    @staticmethod
    def queue_rank(order):
        vip_first = order.priority != 'Darurat' and order.customer_tier == 'VIP'
        return (-ServiceOrder.PRIORITIES.index(order.priority), not vip_first, order.created_at, order.order_id)

    def sort_queue(self, orders):
        return sorted((o for o in orders if o.status == 'Antrean'), key=self.queue_rank)

    def assign(self, order, mechanics, orders=()):
        plan = self.plan(order, mechanics, orders)
        return plan.mechanic, plan.slot

    def plan(self, order, mechanics, orders=()):
        if order.status != 'Antrean':
            raise ValueError('Hanya order Antrean yang bisa dijadwalkan.')
        now = self.__clock()
        closing = datetime.combine(now.date(), self.__closing)
        end = now + timedelta(minutes=order.minutes)
        if now.time() < self.__opening or now >= closing:
            return Schedule(message=f'Bengkel tutup. Mulai servis pada jam kerja {self.__opening:%H.%M}–{self.__closing:%H.%M}.')
        if end > closing:
            return Schedule(message=f'Servis perlu {order.minutes} menit dan melewati jam tutup {self.__closing:%H.%M}. '
                                    'Jadwalkan lebih awal pada hari kerja berikutnya.')

        active = [o for o in orders if o.status == 'Dikerjakan']
        current = next((o for o in active if o.vehicle.plate == order.vehicle.plate), None)
        if current:
            return Schedule(message=f'{order.vehicle.plate} masih dikerjakan pada order {current.order_id}. '
                                    'Tunggu hingga pekerjaan itu selesai.', related=(current,))

        skill = order.package.skill
        qualified = [m for m in mechanics if m.can_handle(skill)]
        if not qualified:
            return Schedule(message=f'Belum ada mekanik aktif dengan keahlian {skill}. '
                                    'Buka Data master, lalu periksa keahlian dan status aktif mekanik.',
                            manage_mechanics=True)

        busy = {o.mechanic.mechanic_id: o for o in active if o.mechanic}
        available = [m for m in qualified if m.mechanic_id not in busy]
        if not available:
            jobs = tuple(busy[m.mechanic_id] for m in qualified)
            details = '\n'.join(f'{job.mechanic.name} mengerjakan {job.order_id} ({job.vehicle.plate}).' for job in jobs)
            return Schedule(message=f'Semua mekanik {skill} sedang bekerja.\n{details}\n\n'
                                    'Setelah salah satu pekerjaan selesai, pilih order tersebut dan klik Selesaikan. '
                                    'Kemudian coba Mulai lagi.', related=jobs)

        completed_today = {}
        for job in orders:
            if job.mechanic and job.completed_at and job.completed_at.date() == now.date():
                key = job.mechanic.mechanic_id
                completed_today[key] = completed_today.get(key, 0) + job.minutes
        available.sort(key=lambda m: (completed_today.get(m.mechanic_id, 0), len(m.skills), m.mechanic_id))
        active_plates = {o.vehicle.plate for o in active}
        earlier = [
            job for job in self.sort_queue(orders)
            if job.order_id != order.order_id and self.queue_rank(job) < self.queue_rank(order)
            and job.vehicle.plate not in active_plates and now + timedelta(minutes=job.minutes) <= closing
        ]
        blockers = {}
        for mechanic in available:
            first = next((job for job in earlier if mechanic.can_handle(job.package.skill)), None)
            if first is None:
                return Schedule(mechanic, (now, end))
            blockers[first.order_id] = first
        jobs = tuple(sorted(blockers.values(), key=self.queue_rank))
        lead = jobs[0]
        reason = ('prioritas lebih tinggi' if lead.priority != order.priority else
                  'giliran VIP' if order.priority != 'Darurat' and lead.customer_tier != order.customer_tier else
                  'urutan masuk')
        return Schedule(message=f'Order {lead.order_id} ({lead.vehicle.plate}) mendapat giliran lebih dulu karena {reason}. '
                                f'Pilih order tersebut dan klik Mulai. Coba lagi saat mekanik {skill} tersedia.',
                        related=jobs)
