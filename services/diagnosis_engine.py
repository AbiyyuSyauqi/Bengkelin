from dataclasses import dataclass, field


@dataclass(frozen=True)
class DiagnosticArea:
    title: str
    skill: str
    package_ids: tuple[str, ...]
    part_id: str
    inspection: str
    rules: tuple = field(hash=False)

    def package_for(self, packages):
        catalog = {item.package_id: item for item in packages}
        for key in self.package_ids:
            if key in catalog and catalog[key].skill == self.skill:
                return catalog[key]
        return next((item for item in packages if item.skill == self.skill and
                     item.package_id not in {'GANTI-OLI', 'GANTI-RANTAI'}), None)


class DiagnosisEngine:
    _areas = (
        DiagnosticArea('Starter & kelistrikan', 'kelistrikan', ('LISTRIK', 'STARTER'), 'AKI-01',
            'Periksa tegangan aki, terminal dan sistem pengisian.', (
                ('all', {'sulit starter', 'lampu redup'}, 'indikasi kelistrikan', None),
                ('Motorcycle', {'starter elektrik tidak bekerja', 'klakson lemah'}, 'indikasi kelistrikan', None),
                ('all', {'indikasi kelistrikan'}, 'aki lemah atau koneksi aki bermasalah',
                 'Periksa tegangan aki, terminal dan sistem pengisian.'),
            )),
        DiagnosticArea('Rem', 'rem', ('REM', 'REM-CEK'), 'REM',
            'Periksa kondisi kampas dan cakram. Hentikan penggunaan jika pengereman terasa tidak aman.', (
                ('all', {'rem berdecit', 'pengereman lemah'}, 'indikasi sistem rem', None),
                ('all', {'indikasi sistem rem'}, 'kampas rem aus atau gangguan sistem rem',
                 'Hentikan penggunaan jika rem tidak aman; periksa kampas, cakram dan sistem rem.'),
            )),
        DiagnosticArea('Sistem pendingin', 'mesin', ('SERVIS', 'TUNE'), 'COOLANT',
            'Periksa level cairan dan jejak kebocoran setelah mesin dingin.', (
                ('all', {'mesin panas', 'cairan pendingin berkurang'}, 'indikasi gangguan pendinginan', None),
                ('all', {'indikasi gangguan pendinginan'}, 'kebocoran atau gangguan sistem pendingin',
                 'Periksa sistem pendingin saat mesin dingin.'),
            )),
        DiagnosticArea('Ban & kemudi', 'roda', ('BAN',), 'BAN-16',
            'Periksa kondisi ban, tekanan angin dan keselarasan roda.', (
                ('Car', {'getaran setir', 'ban aus tidak merata'}, 'gangguan keseimbangan atau keselarasan roda',
                 'Periksa tekanan ban, balancing dan spooring.'),
            )),
        DiagnosticArea('Rantai & sproket', 'mesin', ('GANTI-RANTAI', 'SERVIS'), 'RANTAI-KIT',
            'Periksa kondisi dan ketegangan rantai sesuai spesifikasi.', (
                ('Motorcycle', {'rantai berisik', 'tarikan tersendat'}, 'rantai atau sproket aus/kendur',
                 'Periksa kondisi dan ketegangan rantai sesuai spesifikasi.'),
            )),
        DiagnosticArea('Performa mesin', 'mesin', ('TUNE', 'SERVIS'), 'BUSI',
            'Periksa sistem pengapian dan suplai bahan bakar. Baca kode kesalahan bila lampu indikator menyala.', (
                ('all', {'mesin brebet', 'tenaga turun'}, 'gangguan pengapian atau suplai bahan bakar',
                 'Periksa busi, filter udara dan suplai bahan bakar.'),
                ('all', {'lampu mesin menyala', 'mesin tersendat'}, 'indikasi gangguan manajemen mesin',
                 'Periksa kode kesalahan dengan alat diagnostik dan lakukan inspeksi.'),
            )),
        DiagnosticArea('Kebocoran oli', 'mesin', ('SERVIS', 'GANTI-OLI'), 'OLI',
            'Periksa level oli dan sumber kebocoran sebelum melanjutkan penggunaan.', (
                ('all', {'oli bocor', 'bau oli terbakar'}, 'indikasi kebocoran pelumas',
                 'Periksa seal dan kebocoran sebelum melanjutkan penggunaan.'),
            )),
        DiagnosticArea('Suspensi', 'suspensi', ('SUSPENSI',), 'BUSHING',
            'Periksa shock absorber, bushing dan sambungan suspensi.', (
                ('Car', {'bunyi suspensi', 'mobil limbung'}, 'indikasi gangguan suspensi',
                 'Periksa bushing, shock absorber dan sambungan suspensi.'),
            )),
    )
    _rules = tuple(rule for area in _areas for rule in area.rules)
    _conclusions = {rule[2] for rule in _rules}
    _aliases = {
        'susah starter': 'sulit starter',
        'sukar starter': 'sulit starter',
        'lampu redup sekali': 'lampu redup',
        'rem bunyi': 'rem berdecit',
        'mesin overheat': 'mesin panas',
        'mesin ndut-ndutan': 'mesin brebet',
        'tenaga lemah': 'tenaga turun',
        'air radiator berkurang': 'cairan pendingin berkurang',
    }

    def areas(self, vehicle):
        kind = type(vehicle).__name__
        areas = {}
        for area in self._areas:
            symptoms = set()
            for target, required, _, _ in area.rules:
                if target in ('all', kind):
                    symptoms.update(required - self._conclusions)
            if symptoms:
                areas[area] = sorted(symptoms)
        return areas

    def symptoms(self, vehicle):
        return sorted({symptom for options in self.areas(vehicle).values() for symptom in options})

    def diagnose(self, vehicle, symptoms):
        if isinstance(symptoms, str):
            raise ValueError('Gejala harus berupa daftar string.')
        observed = {self._aliases.get(s.strip().lower(), s.strip().lower()) for s in symptoms if s.strip()}
        if not observed:
            return []
        facts = observed - self._conclusions
        kind = type(vehicle).__name__
        evidence = {fact: {fact} for fact in facts}
        results = {}
        previous = None
        while previous != facts:
            previous = facts.copy()
            for target, required, conclusion, check in self._rules:
                if target not in ('all', kind) or not required <= facts:
                    continue
                supporting = set().union(*(evidence[fact] for fact in required))
                if conclusion not in facts:
                    facts.add(conclusion)
                    evidence[conclusion] = supporting
                if check:
                    results[conclusion] = {
                        'cause': conclusion, 'score': 1.0, 'evidence': sorted(supporting),
                        'recommendation': check, 'note': 'Skor kecocokan aturan, bukan probabilitas. Perlu verifikasi mekanik.',
                    }
        if not results:
            return [{
                'cause': 'Data gejala belum cukup', 'score': 0.0, 'evidence': sorted(observed),
                'recommendation': 'Lengkapi gejala dan lakukan pemeriksaan mekanik.',
                'note': 'Tidak ada aturan lengkap yang cocok.',
            }]
        return sorted(results.values(), key=lambda item: item['cause'])
