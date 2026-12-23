from abc import ABC, abstractmethod

class Customer(ABC):
    tier = 'Reguler'

    def __init__(self, customer_id, name, phone):
        if not all(isinstance(v, str) and v.strip() for v in (customer_id, name, phone)):
            raise ValueError('Identitas pelanggan wajib diisi.')
        self.customer_id = customer_id.strip()
        self.name = name.strip()
        self.phone = phone.strip()

    @abstractmethod
    def discount_rate(self):
        pass

class RegularCustomer(Customer):
    def discount_rate(self):
        return 0.0

class VIPCustomer(Customer):
    tier = 'VIP'

    def __init__(self, customer_id, name, phone, rate=0.1):
        super().__init__(customer_id, name, phone)
        if not 0 <= rate <= 1:
            raise ValueError('Diskon harus antara 0 dan 1.')
        self.__rate = rate

    def discount_rate(self):
        return self.__rate
