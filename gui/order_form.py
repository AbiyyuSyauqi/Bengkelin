import sqlite3
from tkinter import ttk

from gui.components import MUTED, PANEL, SOFT, TEXT, button, combo, ctk, entry, label, paragraph, rupiah
from models.customer import Customer
from models.part import Part
from models.service_order import ServiceOrder
from models.service_package import ServicePackage
from models.vehicle import Vehicle
from services.maintenance_predictor import MaintenancePredictor


class OrderForm(ctk.CTkToplevel):
    PRIORITY_GUIDE = (
        ('Normal', 'Servis rutin atau keluhan ringan.'),
        ('Tinggi', 'Fungsi terganggu dan perlu diperiksa segera.'),
        ('Darurat', 'Ada bahaya langsung atau kendaraan tidak aman.'),
    )

    def __init__(self, app, vehicles, packages, parts, vehicle, package, notes, suggestion, order):
        super().__init__(app, fg_color=PANEL)
        self.app = app
        self.order = order
        self.vehicles = vehicles
        self.packages = packages
        self.parts = parts
        self.chosen = {item.part_id: item.qty for item in order.usages} if order else {}
        self.auto_part = None
        self.fields = {}
        self.title('Ubah order' if order else 'Buat order servis')
        self.geometry('880x635')
        self.transient(app)
        self.grab_set()
        self.bind('<Escape>', lambda _event: self.destroy())

        heading = f'Ubah order {order.order_id}' if order else 'Order servis baru'
        label(self, heading, 22, True).pack(anchor='w', padx=22, pady=(14, 0))
        label(self, 'Periksa komponen dan jumlahnya sebelum menyimpan. Stok berkurang saat servis dimulai.',
              12, color=MUTED).pack(anchor='w', padx=22, pady=(0, 4))

        actions = ctk.CTkFrame(self, fg_color='transparent')
        actions.pack(side='bottom', fill='x', padx=22, pady=(4, 14))
        button(actions, 'Simpan perubahan' if order else 'Buat order', self.save).pack(side='right')
        button(actions, 'Batal', self.destroy, True, width=84).pack(side='right', padx=10)
        self.error = label(actions, '', 12, color=('#A43C39', '#FF9994'), wraplength=540, justify='left')
        self.error.pack(side='left', fill='x', expand=True)

        body = ctk.CTkFrame(self, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=22)
        body.grid_columnconfigure((0, 1), weight=1, uniform='order')
        body.grid_rowconfigure(0, weight=1)
        form = ctk.CTkFrame(body, fg_color='transparent')
        form.grid(row=0, column=0, sticky='nsew', padx=(0, 12))
        right = ctk.CTkFrame(body, fg_color='transparent')
        right.grid(row=0, column=1, sticky='nsew', padx=(12, 0))

        selected_vehicle = next((k for k, v in vehicles.items() if v.plate == vehicle), next(iter(vehicles)))
        selected_package = next((k for k, p in packages.items() if p.package_id == package), next(iter(packages)))
        self.origin = (selected_vehicle, selected_package)
        for key, caption, choices, default in (
            ('vehicle', 'Kendaraan', vehicles, selected_vehicle),
            ('package', 'Paket servis', packages, selected_package),
            ('km', 'Kilometer', None, order.odometer if order else vehicles[selected_vehicle].odometer),
            ('priority', 'Prioritas', ServiceOrder.PRIORITIES, order.priority if order else 'Normal'),
            ('notes', 'Keluhan / catatan servis', None, notes),
        ):
            label(form, caption, 12, True, height=21).pack(anchor='w', pady=(6, 2))
            if choices is None:
                field = entry(form, default)
            else:
                callback = self.change_context if key in ('vehicle', 'package') else None
                field = combo(form, choices, default, command=callback)
            field.pack(fill='x')
            self.fields[key] = field
            if order and key in ('vehicle', 'package', 'km'):
                field.configure(state='disabled')
                if choices is not None and not isinstance(field, ttk.Combobox):
                    field.configure(text_color_disabled=MUTED)
        self.fields['km'].bind('<KeyRelease>', self.preview_schedule)

        guide = ctk.CTkFrame(form, fg_color=SOFT, corner_radius=13)
        guide.pack(fill='x', pady=(13, 0))
        guide.grid_columnconfigure(1, weight=1)
        label(guide, 'Pilih prioritas sesuai kondisi kendaraan', 12, True, height=22).grid(
            row=0, column=0, columnspan=2, padx=12, pady=(8, 3), sticky='w')
        for i, (level, hint) in enumerate(self.PRIORITY_GUIDE, 1):
            pad = (0, 9 if i == 3 else 2)
            label(guide, level, 12, True, height=22).grid(row=i, column=0, sticky='nw', padx=(12, 8), pady=pad)
            label(guide, hint, 12, color=MUTED, height=22, wraplength=305, justify='left').grid(
                row=i, column=1, sticky='w', padx=(0, 8), pady=pad)

        label(right, 'Komponen yang digunakan', 12, True, height=21).pack(anchor='w', pady=(6, 2))
        self.part_labels = {f'{p.part_id} | {p.name}': p for p in parts.values()}
        self.picker = combo(right, self.part_labels, command=self.select_part)
        self.picker.pack(fill='x')
        add_row = ctk.CTkFrame(right, fg_color='transparent')
        add_row.pack(fill='x', pady=(8, 3))
        label(add_row, 'Jumlah', 12, color=MUTED).pack(side='left', padx=(0, 8))
        self.qty = entry(add_row, 1)
        self.qty.pack(side='left', fill='x', expand=True, padx=(0, 8))
        self.add_button = button(add_row, '+ Tambahkan komponen', self.add, True, width=186)
        self.add_button.pack(side='right')
        self.hint = paragraph(right, '', width=360)
        self.hint.pack(fill='x', pady=(3, 5))

        estimate = ctk.CTkFrame(right, fg_color=SOFT, corner_radius=13)
        estimate.pack(side='bottom', fill='x', pady=(8, 0))
        self.details = label(estimate, '', 12, color=MUTED, justify='left')
        self.details.pack(fill='x', padx=14, pady=(9, 0))
        self.total = label(estimate, '', 19, True)
        self.total.pack(fill='x', padx=14, pady=(2, 10))
        self.schedule = paragraph(right, '', 12, MUTED, 370)
        self.schedule.pack(side='bottom', fill='x', pady=(6, 4))
        if hasattr(ctk, 'CTkScrollableFrame'):
            self.partlist = ctk.CTkScrollableFrame(right, fg_color='transparent', height=110,
                                                  scrollbar_button_color=SOFT, scrollbar_button_hover_color=MUTED)
        else:
            self.partlist = ctk.CTkFrame(right, fg_color='transparent')
        self.partlist.pack(fill='both', expand=True)
        if not parts:
            self.add_button.configure(state='disabled')
        if suggestion and not order:
            self.suggest(suggestion)
        else:
            self.hint.configure(text='Pilih komponen yang dipakai. Kosongkan jika hanya pemeriksaan.')
        self.select_part(self.picker.get())
        self.refresh()

    def suggest(self, part_id):
        part = self.parts.get(part_id)
        if not part:
            self.hint.configure(text=f'Komponen {part_id} belum ada di persediaan. Pilih manual jika diperlukan.')
            return
        if part.stock <= 0:
            self.hint.configure(text=f'Stok {part.name} habis. Restok atau pilih komponen lain yang sesuai.')
            return
        self.auto_part = part_id
        self.chosen[part_id] = 1
        self.picker.set(f'{part_id} | {part.name}')
        self.hint.configure(text='Usulan diagnosis sudah masuk estimasi. Pastikan kecocokan dan hapus jika hanya pemeriksaan.')

    def change_context(self, _value):
        context = self.fields['vehicle'].get(), self.fields['package'].get()
        if context == self.origin:
            return
        if context[0] != self.origin[0]:
            km = self.fields['km']
            km.delete(0, 'end')
            km.insert(0, str(self.vehicles[context[0]].odometer))
            self.fields['notes'].delete(0, 'end')
        if self.auto_part:
            self.chosen.pop(self.auto_part, None)
            self.auto_part = None
        self.origin = context
        self.hint.configure(text='Kendaraan atau paket berubah. Periksa kembali pilihan komponen.')
        self.select_part(self.picker.get())
        self.refresh()

    def select_part(self, value):
        part = self.part_labels.get(value)
        if not part:
            return
        current = self.chosen.get(part.part_id)
        self.qty.delete(0, 'end')
        self.qty.insert(0, str(current or 1))
        self.add_button.configure(text='Perbarui jumlah' if current else '+ Tambahkan komponen')

    def add(self):
        part = self.part_labels[self.picker.get()]
        try:
            qty = int(self.qty.get())
        except ValueError:
            self.error.configure(text='Masukkan jumlah dalam angka bulat.')
            return
        if not 0 < qty <= part.stock:
            self.error.configure(text=f'Periksa jumlah. Stok {part.name} tersisa {part.stock}.')
            return
        self.chosen[part.part_id] = qty
        self.select_part(self.picker.get())
        self.refresh()

    def remove(self, key):
        self.chosen.pop(key, None)
        if self.auto_part == key:
            self.auto_part = None
            self.hint.configure(text='Usulan dihapus. Tambahkan komponen lain bila diperlukan.')
        self.select_part(self.picker.get())
        self.refresh()

    def values(self):
        return dict(priority=self.fields['priority'].get(), notes=self.fields['notes'].get(), parts=self.chosen)

    def preview_schedule(self, _event=None):
        vehicle = self.vehicles[self.fields['vehicle'].get()]
        try:
            km = int(self.fields['km'].get())
        except ValueError:
            km = -1
        if km < 0 or (not self.order and km < vehicle.odometer):
            self.schedule.configure(text='Periksa kilometer kendaraan untuk melihat target berikutnya.')
            return
        if self.order:
            recorded = {u.part_id: u for u in self.order.usages}
        else:
            recorded = {}
        parts = [recorded.get(key, self.parts[key]) for key in self.chosen]
        targets = MaintenancePredictor.planned_targets(vehicle, km, parts)
        if targets:
            lines = ['Target baru saat Anda klik Selesaikan']
            for category, (target, days) in targets.items():
                distance = f'{target:,}'.replace(',', '.')
                lines.append(f'{category}    {distance} km atau {days} hari setelah servis')
            text = '\n'.join(lines)
        else:
            text = 'Target tetap. Jadwal hanya diperbarui jika order memakai komponen kategori oli, filter atau rem.'
        self.schedule.configure(text=text)

    def create_or_quote(self, save):
        if self.order:
            action = self.app.service.revise_order if save else self.app.service.quote_revision
            return action(self.order.order_id, **self.values())
        vehicle = self.vehicles[self.fields['vehicle'].get()]
        package = self.packages[self.fields['package'].get()]
        data = dict(plate=vehicle.plate, package_id=package.package_id, **self.values())
        if save:
            try:
                data['odometer'] = int(self.fields['km'].get())
            except ValueError:
                raise ValueError('Isi kilometer dengan angka bulat tanpa tanda pemisah.') from None
            return self.app.service.create_order(data)
        return self.app.service.quote(data)

    def refresh(self):
        self.error.configure(text='')
        self.preview_schedule()
        for child in self.partlist.winfo_children():
            child.destroy()
        for key, qty in self.chosen.items():
            part = self.parts[key]
            row = ctk.CTkFrame(self.partlist, fg_color=SOFT, corner_radius=10)
            row.pack(fill='x', pady=3)
            button(row, 'Hapus', lambda k=key: self.remove(k), True, width=67).pack(side='right', padx=4, pady=3)
            caption = f'{part.name} × {qty}'
            if self.auto_part == key:
                caption += '  (usulan)'
            label(row, caption, 12, True, wraplength=260, justify='left').pack(side='left', padx=10)
        if not self.chosen:
            label(self.partlist, 'Belum ada komponen dipilih.', 12, color=MUTED).pack(anchor='w', pady=3)
        try:
            estimate = self.create_or_quote(False)
        except (ValueError, KeyError, sqlite3.Error) as error:
            self.error.configure(text=str(error))
            self.total.configure(text='Periksa kembali order')
            self.details.configure(text='')
            return
        part_cost = sum(item.subtotal() for item in estimate.usages)
        self.details.configure(text=f'Jasa {rupiah(estimate.labor)}   •   Komponen {rupiah(part_cost)}\n'
                                    f'Diskon {estimate.discount:.0%}   •   Estimasi {estimate.minutes} menit')
        self.total.configure(text=f'Total {rupiah(estimate.total)}')

    def save(self):
        try:
            saved = self.create_or_quote(True)
        except (ValueError, KeyError, sqlite3.Error) as error:
            self.error.configure(text=str(error))
            return
        self.destroy()
        self.app.filter_status = 'Semua'
        self.app.show('Order servis')
        self.app.focus_order(saved.order_id)
        action = 'diperbarui' if self.order else 'dibuat'
        self.app.notify(f'Order {saved.order_id} {action}.')


def open_order_form(app, vehicle=None, package=None, notes='', suggestion=None, order=None):
    if order:
        if order.status != 'Antrean':
            raise ValueError('Hanya order dalam antrean yang dapat diubah.')
        vehicle, package, notes = order.vehicle.plate, order.package.package_id, order.notes
    owners = {c.customer_id: c.name for c in app.repo.query(Customer)}
    vehicles = {f'{v.plate} | {owners[v.customer_id]}': v for v in app.repo.query(Vehicle)}
    packages = {f'{p.package_id} | {p.name}': p for p in app.repo.query(ServicePackage)}
    parts = {p.part_id: p for p in app.repo.query(Part)}
    if not vehicles or not packages:
        raise ValueError('Daftarkan kendaraan dan paket servis melalui Data master terlebih dahulu.')
    return OrderForm(app, vehicles, packages, parts, vehicle, package, notes, suggestion, order)
