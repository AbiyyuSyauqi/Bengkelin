class Mechanic:
    def __init__(self, mechanic_id, skills, active=True, name=None):
        if not mechanic_id or not skills or isinstance(skills, str):
            raise ValueError('ID dan keahlian mekanik wajib diisi.')
        self.mechanic_id = mechanic_id
        self.name = (name or mechanic_id).strip()
        self.skills = frozenset(s.strip().lower() for s in skills if s.strip())
        if not self.skills:
            raise ValueError('Keahlian mekanik kosong.')
        self.__active = bool(active)

    @property
    def active(self):
        return self.__active

    def set_active(self, active):
        self.__active = bool(active)

    def can_handle(self, skill):
        return self.__active and skill.lower() in self.skills
