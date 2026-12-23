from queue import Empty, Queue
from threading import Thread

from gui.components import (
    DataTable, FONT, MUTED, SOFT, TEXT, button, combo,
    ctk, label, panel, paragraph, resolved, title, tk,
)
from models.customer import Customer
from models.service_package import ServicePackage
from models.vehicle import Motorcycle, Vehicle
from services.diagnosis_engine import DiagnosisEngine
from services.gemini_classifier import GeminiClassifier, GeminiError


CHOOSE_AREA = 'Pilih kategori kerusakan'
CHOOSE_SYMPTOM = 'Tambahkan gejala'


class VehicleTable(DataTable):
    def matches(self, term, values):
        compact = ''.join(term.split())
        return super().matches(term, values) or compact in ''.join(values[0].casefold().split())


class DiagnosisPanel(ctk.CTkFrame):
    def __init__(self, root, app):
        super().__init__(root, fg_color='transparent')
        self.app = app
        self.engine = DiagnosisEngine()
        self.ai = GeminiClassifier()
        self.showing_analysis = False
        self.selected = set()
        self.poll_id = None
        self.revision = 0
        self.vehicles = {v.plate: v for v in app.repo.query(Vehicle)}
        self.vehicle = None
        if not self.vehicles:
            empty = panel(self)
            empty.pack(fill='x')
            title(empty, 'Tambahkan kendaraan', 'Daftarkan kendaraan untuk membuka pemeriksaan.')
            button(empty, 'Buka Data master', lambda: app.show('Data master')).pack(anchor='w', padx=16, pady=16)
            return

        self.customers = {c.customer_id: c for c in app.repo.query(Customer)}
        self.finder = panel(self)
        self.finder.pack(fill='x')
        title(self.finder, 'Cari kendaraan', 'Cari plat, nama pemilik atau ID pelanggan. Klik satu baris untuk memulai diagnosis.')
        rows = []
        for vehicle in self.vehicles.values():
            owner = self.customers[vehicle.customer_id]
            kind = 'Motor' if isinstance(vehicle, Motorcycle) else 'Mobil'
            rows.append((vehicle.plate, (vehicle.plate, owner.name, owner.customer_id, kind,
                                         f'{vehicle.odometer:,}'.replace(',', '.'), owner.tier)))
        self.vehicle_table = VehicleTable(
            self.finder, [('Plat', 115), ('Pemilik', 165), ('ID pelanggan', 125),
                          ('Jenis', 82), ('Km saat ini', 105), ('Keanggotaan', 120)], rows, height=8,
        )
        self.vehicle_table.pack(fill='x', padx=5, pady=(0, 5))
        self.vehicle_table.tree.bind('<<TreeviewSelect>>', self.select_vehicle)
        self.vehicle_table.search.bind('<Return>', self.select_vehicle)
        self.search_hint = label(self.finder, 'Jika hanya ada satu hasil, tekan Enter untuk memilih.', 12, color=MUTED)
        self.search_hint.pack(anchor='w', padx=16, pady=(0, 12))
        self.vehicle_table.bind('<Map>', lambda _event: self.vehicle_table.search.focus_set())

        self.examination = ctk.CTkFrame(self, fg_color='transparent')
        vehicle_card = panel(self.examination)
        vehicle_card.pack(fill='x', pady=(0, 14))
        row = ctk.CTkFrame(vehicle_card, fg_color='transparent')
        row.pack(fill='x', padx=18, pady=13)
        button(row, 'Ganti kendaraan', self.find_vehicle, secondary=True).pack(side='right')
        self.vehicle_title = label(row, '', 15, True, wraplength=350, justify='left')
        self.vehicle_title.pack(side='left', padx=(0, 16))
        self.vehicle_info = label(row, '', 12, color=MUTED)
        self.vehicle_info.pack(side='left')

        paths = ctk.CTkFrame(self.examination, fg_color='transparent')
        paths.pack(fill='x', pady=(0, 14))
        paths.grid_columnconfigure((0, 1), weight=1, uniform='diagnosis')
        manual = panel(paths)
        manual.grid(row=0, column=0, sticky='nsew', padx=(0, 7))
        assisted = panel(paths)
        assisted.grid(row=0, column=1, sticky='nsew', padx=(7, 0))
        self.build_manual(manual)
        self.build_assisted(assisted)

        results = panel(self.examination)
        results.pack(fill='x')
        title(results, 'Hasil pemeriksaan')
        self.output = ctk.CTkFrame(results, fg_color='transparent')
        self.output.pack(fill='x', padx=16, pady=(4, 16))

    def build_manual(self, parent):
        title(parent, 'Pilih kerusakan', 'Buka kategori, lalu tambahkan gejala yang terlihat.')
        self.area_picker = combo(parent, [CHOOSE_AREA], command=self.change_area)
        self.area_picker.pack(fill='x', padx=16, pady=(2, 8))
        self.symptom_picker = combo(parent, [CHOOSE_SYMPTOM], command=self.add_symptom)
        self.symptom_picker.pack(fill='x', padx=16, pady=(0, 8))
        self.facts = label(parent, 'Gejala belum dipilih.', 12, color=MUTED, wraplength=320, justify='left')
        self.facts.pack(anchor='w', padx=16, pady=(0, 4))
        button(parent, 'Bersihkan pilihan', self.clear_manual, secondary=True).pack(anchor='w', padx=16, pady=(2, 16))

    def build_assisted(self, parent):
        title(parent, 'Ceritakan keluhan')
        label(parent, 'Contoh: Tiap pagi mobil susah distarter. Lampu ikut redup saat kunci diputar.', 12, color=MUTED,
              wraplength=310, justify='left').pack(anchor='w', padx=16, pady=(0, 8))
        input_frame = ctk.CTkFrame(parent, fg_color=SOFT, corner_radius=13)
        input_frame.pack(fill='x', padx=16)
        self.complaint = tk.Text(
            input_frame, width=1, height=3, wrap='word', font=(FONT, 11), bg=resolved(SOFT),
            fg=resolved(TEXT), insertbackground=resolved(TEXT), relief='flat', highlightthickness=0,
        )
        self.complaint.pack(fill='x', padx=10, pady=7)
        self.complaint.bind('<Control-Return>', self.submit_shortcut)
        self.complaint.bind('<<Modified>>', self.complaint_changed)
        self.assist_hint = ('Analisis mengirim jenis kendaraan dan keluhan ke layanan AI. Hindari data pribadi.'
                            if self.ai.configured else 'AI belum tersedia di perangkat ini. Pilih gejala di sebelah kiri.')
        self.assist_status = label(parent, self.assist_hint, 11, color=MUTED, wraplength=320, justify='left')
        self.assist_status.pack(anchor='w', padx=16, pady=(6, 4))
        self.analyze_button = button(parent, 'Analisis dengan AI', self.analyze,
                                     state='normal' if self.ai.configured else 'disabled')
        self.analyze_button.pack(anchor='w', padx=16, pady=(0, 16))

    def complaint_changed(self, _event):
        if self.complaint.edit_modified():
            self.complaint.edit_modified(False)
            if self.showing_analysis:
                self.clear_manual()
            if self.poll_id is None:
                self.assist_status.configure(text=self.assist_hint)

    def find_vehicle(self):
        self.revision += 1
        self.vehicle = None
        self.examination.pack_forget()
        self.finder.pack(fill='x')
        self.vehicle_table.search.delete(0, 'end')
        self.vehicle_table.refresh()
        self.search_hint.configure(text='Jika hanya ada satu hasil, tekan Enter untuk memilih.')
        self.vehicle_table.search.focus_set()
        self.app.canvas.yview_moveto(0)

    def select_vehicle(self, event):
        if self.vehicle is not None:
            return
        if event.widget is self.vehicle_table.tree:
            plate = self.vehicle_table.selected()
            if not plate:
                return
        else:
            self.vehicle_table.refresh()
            rows = self.vehicle_table.tree.get_children()
            if len(rows) != 1:
                self.search_hint.configure(text='Klik baris kendaraan yang sesuai.' if rows else 'Kendaraan tidak ditemukan. Periksa plat atau nama pemilik.')
                return
            plate = rows[0]
        self.change_vehicle(plate)

    def change_vehicle(self, plate):
        self.vehicle = self.vehicles[plate]
        self.finder.pack_forget()
        self.examination.pack(fill='x')
        self.app.canvas.yview_moveto(0)
        owner = self.customers[self.vehicle.customer_id]
        self.vehicle_title.configure(text=f'{plate}   {owner.name}')
        self.complaint.configure(state='normal')
        self.complaint.delete('1.0', 'end')
        self.catalog = {area.title: (area, symptoms) for area, symptoms in self.engine.areas(self.vehicle).items()}
        kind = 'Motor' if isinstance(self.vehicle, Motorcycle) else 'Mobil'
        self.vehicle_info.configure(text=f'{kind}   ·   {self.vehicle.odometer:,} km'.replace(',', '.'))
        self.area_picker.configure(values=[CHOOSE_AREA, *self.catalog])
        self.clear_manual()

    def clear_manual(self):
        self.area_picker.set(CHOOSE_AREA)
        self.change_area(CHOOSE_AREA)

    def change_area(self, area_title):
        self.revision += 1
        self.selected.clear()
        self.refresh_manual()
        self.render_results([], [area_title] if area_title in self.catalog else [])

    def add_symptom(self, symptom):
        if symptom != CHOOSE_SYMPTOM:
            self.revision += 1
            self.selected.add(symptom)
            self.refresh_manual()
            self.render_results(sorted(self.selected), [self.area_picker.get()])

    def refresh_manual(self):
        area_title = self.area_picker.get()
        options = self.catalog[area_title][1] if area_title in self.catalog else []
        remaining = [symptom for symptom in options if symptom not in self.selected]
        self.symptom_picker.configure(values=[CHOOSE_SYMPTOM, *remaining], state='readonly' if remaining else 'disabled')
        self.symptom_picker.set(CHOOSE_SYMPTOM)
        text = ' · '.join(sorted(self.selected)) or 'Gejala belum dipilih.'
        self.facts.configure(text=text)

    def submit_shortcut(self, _event):
        self.analyze()
        return 'break'

    def analyze(self):
        if self.vehicle is None or self.poll_id is not None or not self.ai.configured:
            return
        complaint = self.complaint.get('1.0', 'end-1c').strip()
        if not complaint or len(complaint) > GeminiClassifier.MAX_COMPLAINT:
            self.assist_status.configure(text=f'Isi keluhan dalam 1–{GeminiClassifier.MAX_COMPLAINT} karakter.')
            return
        self.clear_manual()
        revision = self.revision
        queue = Queue()
        kind = 'motor' if isinstance(self.vehicle, Motorcycle) else 'mobil'
        symptoms = self.engine.symptoms(self.vehicle)
        self.analyze_button.configure(state='disabled', text='AI sedang membaca…')
        self.assist_status.configure(text='Menelaah gejala dan menyusun saran pemeriksaan.')
        self.complaint.configure(state='disabled')

        def request():
            try:
                queue.put(self.ai.analyze(complaint, kind, symptoms))
            except GeminiError as error:
                queue.put(error)

        Thread(target=request, daemon=True).start()
        self.poll_id = self.after(80, self.receive, queue, revision, complaint)

    def receive(self, queue, revision, complaint):
        try:
            result = queue.get_nowait()
        except Empty:
            self.poll_id = self.after(80, self.receive, queue, revision, complaint)
            return
        self.poll_id = None
        self.complaint.configure(state='normal')
        self.analyze_button.configure(state='normal', text='Analisis dengan AI')
        self.assist_status.configure(text=self.assist_hint)
        if revision != self.revision:
            return
        if isinstance(result, GeminiError):
            self.assist_status.configure(text=str(result))
            return

        matches = result.symptoms
        areas = [name for name, (_, options) in self.catalog.items() if set(matches).intersection(options)]
        self.area_picker.set(areas[0] if len(areas) == 1 else CHOOSE_AREA)
        self.selected = set(matches) if len(areas) == 1 else set()
        self.refresh_manual()
        self.render_results(matches, areas, complaint, result)
        self.app.update_idletasks()
        canvas = self.app.canvas
        if canvas.winfo_ismapped():
            offset = self.output.winfo_rooty() - canvas.winfo_rooty() + canvas.canvasy(0) - 68
            canvas.yview_moveto(max(0, offset) / max(1, canvas.bbox('all')[3]))

    def render_analysis(self, result):
        summary = ctk.CTkFrame(self.output, fg_color=SOFT, corner_radius=16)
        summary.pack(fill='x', pady=(0, 10))
        for heading, text, color in (
            ('Tanggapan AI', result.explanation, ('#A41E3D', '#FF94A6')),
            ('Kemungkinan penyebab', result.possible_causes, TEXT),
            ('Langkah berikutnya', result.next_steps, TEXT),
        ):
            label(summary, heading, 14, True, color).pack(anchor='w', padx=16, pady=(8, 0))
            paragraph(summary, text, 13, TEXT, 610).pack(fill='x', padx=16)
        note = 'Hasil ini bersifat awal. Mekanik perlu memeriksa kendaraan untuk memastikan penyebabnya.'
        paragraph(summary, note, width=610).pack(fill='x', padx=16, pady=(8, 12))

    def render_results(self, symptoms, areas, complaint=None, analysis=None):
        for child in self.output.winfo_children():
            child.destroy()

        self.showing_analysis = analysis is not None
        if analysis is not None:
            self.render_analysis(analysis)

        if not areas:
            text = ('Belum ada paket servis yang cocok. Lengkapi keluhan atau pilih kategori secara manual.'
                    if complaint is not None else 'Pilih kategori atau analisis keluhan dengan AI.')
            label(self.output, text, color=MUTED, wraplength=620, justify='left').pack(anchor='w')
            return

        if complaint is not None:
            label(self.output, 'Gejala yang dikenali AI  ·  ' + ', '.join(symptoms), 12, True, ('#A41E3D', '#FF879C'),
                  wraplength=620, justify='left').pack(anchor='w', pady=(0, 6))

        advice = self.app.service.advise(self.vehicle, symptoms)
        results = {item['cause']: item for item in advice
                   if item['type'] == 'diagnosis' and item['score']}
        packages = self.app.repo.query(ServicePackage)
        for name in areas:
            area, options = self.catalog[name]
            matches = [results[rule[2]] for rule in area.rules if rule[2] in results]
            card = ctk.CTkFrame(self.output, fg_color=SOFT, corner_radius=16)
            card.pack(fill='x', pady=4)
            header = ctk.CTkFrame(card, fg_color='transparent')
            header.pack(fill='x', padx=15, pady=(8, 4))
            label(header, area.title, 18, True).pack(side='left')
            package = area.package_for(packages)
            if package:
                facts = ', '.join(symptom for symptom in symptoms if symptom in options)
                notes = complaint or (f'{area.title} — {facts}' if facts else area.title)
                action = lambda p=package, n=notes, a=area: self.app.new_order(
                    self.vehicle.plate, p.package_id, n, suggestion=a.part_id)
                button(header, f'Buat order · {package.name}', action, width=170).pack(side='right')
            else:
                label(card, f'Belum ada paket untuk keahlian {area.skill}. Periksa Data master.',
                      12, color=MUTED).pack(anchor='w', padx=15, pady=(0, 6))
            if matches:
                for item in matches:
                    label(card, item['cause'].capitalize(), 14, True, wraplength=630, justify='left').pack(anchor='w', padx=15)
                    label(card, item['recommendation'], 13, wraplength=630, justify='left').pack(anchor='w', padx=15, pady=(2, 10))
            else:
                label(card, area.inspection, 13, wraplength=630, justify='left').pack(anchor='w', padx=15, pady=(0, 10))
        if analysis is None:
            label(self.output, 'Temuan awal perlu dikonfirmasi oleh mekanik.', 12, color=MUTED).pack(anchor='w', pady=(6, 0))
        maintenance = [item for item in advice if item['type'] == 'maintenance']
        if maintenance:
            label(self.output, 'Jadwal perawatan kendaraan', 14, True).pack(anchor='w', pady=(10, 0))
            for item in maintenance:
                info = f"{item['part_id']}   {item['status']}   ({item['reason']})"
                if item['due_km'] is not None:
                    distance = f"{item['due_km']:,}".replace(',', '.')
                    info += f"   —   Target {distance} km atau {item['due_date']}"
                label(self.output, info, 12, color=MUTED, wraplength=630, justify='left').pack(anchor='w')

    def destroy(self):
        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
        super().destroy()
