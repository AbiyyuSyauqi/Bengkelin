from collections import Counter
from tkinter import ttk

from gui.components import DataTable, MUTED, SOFT, TEXT, button, combo, ctk, label, panel, paragraph
from gui.diagnosis import DiagnosisPanel
from models.vehicle import Vehicle
from services.maintenance_predictor import MaintenancePredictor


DAYS = MaintenancePredictor.WARNING_DAYS
PERCENT = MaintenancePredictor.WARNING_PERCENT
STATUS_GUIDE = {
    'Jatuh tempo': (('#A43C39', '#FF9994'), 'Target km atau tanggal sudah tercapai. Jadwalkan servis sekarang.'),
    'Mendekati': (('#8D5B18', '#EAB977'), f'Sisa waktu maksimal {DAYS} hari atau sisa jarak maksimal {PERCENT}% dari interval servis.'),
    'Belum jatuh tempo': (('#216F54', '#80D7B7'), f'Masih lebih dari {DAYS} hari dan sisa jarak lebih dari {PERCENT}% dari interval servis.'),
    'Data belum cukup': (MUTED, 'Komponen ini belum tercatat dalam riwayat servis yang sudah selesai.'),
}
COLUMN_GUIDE = (
    ('Target km', 'Km yang dicatat pada order ditambah interval komponen. Target baru berlaku saat servis selesai.'),
    ('Target tanggal', 'Tanggal selesai ditambah interval waktu. Servis mengikuti batas yang tercapai lebih dulu.'),
    ('Sisa km', 'Target km dikurangi km saat ini. Angka negatif berarti target terlewati. Perbarui kilometer hanya mengubah km saat ini.'),
)


def format_km(value):
    return '—' if value is None else f'{value:,}'.replace(',', '.')


def explain_target(plate, item):
    name = f"{plate}   /   {item['part_id']}"
    if item['due_km'] is None:
        return (f"{name}   Belum ada order selesai yang memakai komponen kategori {item['part_id']}. "
                "Pemeriksaan tanpa pemakaian komponen tidak mengubah target.")
    return (f"{name}   Order {item['last_order']} selesai pada {item['last_date']}.\n"
            f"Target km    {format_km(item['last_km'])} + {format_km(item['km_interval'])} = {format_km(item['due_km'])} km"
            f"      Target tanggal    {item['last_date']} + {item['days_interval']} hari = {item['due_date']}")


class IntelligenceView:
    def diagnosis_view(self, root):
        DiagnosisPanel(root, self).pack(fill='both', expand=True)

    def maintenance_view(self, root):
        data = [
            (vehicle, item)
            for vehicle in self.repo.query(Vehicle)
            for item in self.service.advise(vehicle, [])
            if item['type'] == 'maintenance'
        ]
        counts = Counter(item['status'] for _, item in data)
        bar = ctk.CTkFrame(root, fg_color='transparent')
        bar.pack(fill='x', pady=(0, 14))
        for index, (status, (color, hint)) in enumerate(STATUS_GUIDE.items()):
            bar.grid_columnconfigure(index, weight=1, uniform='maint')
            card = panel(bar)
            card.grid(row=0, column=index, sticky='nsew', padx=4)
            label(card, status, 13, True, color).pack(anchor='w', padx=13, pady=(9, 0))
            total = ctk.CTkFrame(card, fg_color='transparent')
            total.pack(anchor='w', padx=13)
            label(total, str(counts[status]), 26, True).pack(side='left')
            label(total, 'komponen', 11, color=MUTED).pack(side='left', padx=7, pady=(6, 0))
            paragraph(card, hint).pack(fill='x', padx=13, pady=(5, 14))

        box = panel(root)
        box.pack(fill='x')
        header = ctk.CTkFrame(box, fg_color='transparent')
        header.pack(fill='x', padx=16, pady=(12, 10))
        label(header, 'Jadwal perawatan kendaraan', 17, True).pack(side='left')

        def changed(value):
            self.maintenance_filter = value
            self.show('Perawatan')

        states = ['Semua', *STATUS_GUIDE]
        picker = combo(header, states, self.maintenance_filter, command=changed)
        picker.configure(width=23 if isinstance(picker, ttk.Combobox) else 185)
        picker.pack(side='right')
        label(header, 'Status', 12, color=MUTED).pack(side='right', padx=10)

        guide = ctk.CTkFrame(box, fg_color=SOFT, corner_radius=13)
        guide.pack(fill='x', padx=14, pady=(0, 4))
        for index, (heading, hint) in enumerate(COLUMN_GUIDE):
            guide.grid_columnconfigure(index, weight=1, uniform='guide')
            label(guide, heading, 13, True).grid(row=0, column=index, sticky='w', padx=14, pady=(6, 0))
            paragraph(guide, hint, width=200).grid(row=1, column=index, sticky='new', padx=14, pady=(0, 12))

        hint = 'Pilih baris untuk melihat riwayat dan perhitungan target komponen.'
        detail = paragraph(box, hint, 12, TEXT, width=650)
        detail.pack(fill='x', padx=18, pady=(5, 0))
        rows = []
        plates = {}
        items = {}
        data.sort(key=lambda pair: states.index(pair[1]['status']))
        for vehicle, item in data:
            if self.maintenance_filter not in ('Semua', item['status']):
                continue
            key = vehicle.plate + '|' + item['part_id']
            plates[key] = vehicle.plate
            items[key] = item
            rows.append((key, (
                vehicle.plate, item['part_id'], item['status'], item['reason'],
                format_km(vehicle.odometer), format_km(item['due_km']),
                item['due_date'] or '—', format_km(item['remaining_km']),
            )))
        columns = [
            ('Plat', 100), ('Komponen', 93), ('Status', 151), ('Alasan', 172),
            ('Km saat ini', 98), ('Target km', 94), ('Target tanggal', 125), ('Sisa km', 82),
        ]
        table = DataTable(box, columns, rows, height=10)
        table.pack(fill='x')

        def update_detail(_event):
            key = table.selected()
            detail.configure(text=explain_target(plates[key], items[key]) if key else hint)

        table.tree.bind('<<TreeviewSelect>>', update_detail)
        for index, (_, width) in enumerate(columns):
            table.tree.column(str(index), minwidth=width)
        button(box, 'Perbarui kilometer', lambda: self.guard(lambda: self.odometer(plates[table.require()])),
               secondary=True).pack(anchor='w', padx=16, pady=(0, 14))
