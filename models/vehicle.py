from abc import ABC, abstractmethod

class Vehicle(ABC):
    def __init__(self, plate: str, odometer: int, customer_id: str):
        if not isinstance(plate, str) or not plate.strip() or not customer_id:
            raise ValueError('Plat dan ID pelanggan wajib diisi.')
        if type(odometer) is not int or odometer < 0:
            raise ValueError('Kilometer harus bilangan bulat nonnegatif.')
        self.plate = ' '.join(plate.upper().split())
        self.__odometer = odometer
        self.customer_id = customer_id

    @property
    def odometer(self):
        return self.__odometer

    def update_odometer(self, km):
        if type(km) is not int or km < self.__odometer:
            raise ValueError('Kilometer tidak boleh turun.')
        self.__odometer = km

    @abstractmethod
    def service_factor(self) -> float:
        pass

class Car(Vehicle):
    def service_factor(self):
        return 1.5

class Motorcycle(Vehicle):
    def service_factor(self):
        return 1.0
