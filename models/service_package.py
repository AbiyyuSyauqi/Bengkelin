from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from math import ceil

@dataclass(frozen=True)
class ServicePackage:
    package_id: str
    base_price: int
    base_minutes: int
    skill: str
    name: str = ""

    def __post_init__(self):
        if not self.package_id or not isinstance(self.skill, str) or not self.skill.strip() or type(self.base_price) is not int or self.base_price < 0 or type(self.base_minutes) is not int or self.base_minutes <= 0:
            raise ValueError('Paket servis tidak valid.')
        object.__setattr__(self, 'skill', self.skill.strip().lower())
        object.__setattr__(self, 'name', self.name.strip() or self.package_id)

    def quote(self, vehicle):
        factor = vehicle.service_factor()
        cost = int((Decimal(self.base_price) * Decimal(str(factor))).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        return cost, ceil(self.base_minutes * factor)
