from dataclasses import dataclass

class Part:
    def __init__(self, part_id, stock, price, min_stock, name=None, category=None):
        if not part_id or any(type(v) is not int or v < 0 for v in (stock, price, min_stock)):
            raise ValueError('Data suku cadang tidak valid.')
        self.part_id = part_id
        self.__stock = stock
        self.price = price
        self.min_stock = min_stock
        self.name = (name or part_id).strip()
        self.category = (category or (part_id if part_id in ('OLI','FILTER','REM') else 'LAINNYA')).upper()
        if self.category not in ('OLI','FILTER','REM','LAINNYA') or not self.name:
            raise ValueError('Kategori atau nama komponen tidak valid.')

    @property
    def stock(self):
        return self.__stock

    def deduct(self, qty):
        if type(qty) is not int or qty <= 0 or qty > self.__stock:
            raise ValueError(f'Stok {self.part_id} tidak mencukupi atau jumlah tidak valid.')
        self.__stock -= qty

    def restock(self, qty):
        if type(qty) is not int or qty <= 0:
            raise ValueError('Jumlah restok harus positif.')
        self.__stock += qty

    def low_stock(self):
        return self.__stock <= self.min_stock

@dataclass(frozen=True)
class PartUsage:
    part_id: str
    qty: int
    unit_price: int
    category: str = ""

    def __post_init__(self):
        if not self.part_id or type(self.qty) is not int or self.qty <= 0 or type(self.unit_price) is not int or self.unit_price < 0:
            raise ValueError('Rincian penggunaan suku cadang tidak valid.')

    def subtotal(self):
        return self.qty * self.unit_price
