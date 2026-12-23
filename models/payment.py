from dataclasses import dataclass, field
from datetime import datetime

@dataclass(frozen=True)
class Payment:
    payment_id: str
    amount: int
    method: str
    paid_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self):
        if not self.payment_id or type(self.amount) is not int or self.amount < 0 or self.method not in ('Tunai', 'Transfer', 'QRIS'):
            raise ValueError('Data pembayaran tidak valid.')
        if self.paid_at is None:
            object.__setattr__(self, 'paid_at', datetime.now())

    def validate(self, total):
        return self.amount == total

    def receipt(self):
        return f'Pembayaran: {self.payment_id}\nTanggal: {self.paid_at:%Y-%m-%d %H:%M}\nMetode: {self.method}\nTotal: Rp{self.amount:,}\nStatus: Lunas\n'
