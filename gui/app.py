from datetime import datetime, time, timedelta
from pathlib import Path
import sqlite3
from tkinter import filedialog, messagebox

from cli import build_services
from gui.components import (
    ACCENT, BG, MUTED, NAV, NAV_H, SOFT, TEXT, WHITE, button, combo, ctk, label,
    panel, resolved, scrollbar, title, tk, ttk,
)
from gui.dashboard import DashboardView
from gui.intelligence import IntelligenceView
from gui.master import MasterView
from gui.reports import ReportView
from gui.showroom import Showroom
from gui.toolkit import ENGINE
from gui.workshop import WorkshopView
from services.stock_advisor import StockAdvisor


class BengkelApp(ctk.CTk, DashboardView, MasterView, WorkshopView, IntelligenceView, ReportView):
    NAV_ITEMS = (
        ('Operasional', 'Dashboard'), ('Operasional', 'Order servis'),
        ('Operasional', 'Data master'), ('Operasional', 'Persediaan'),
        ('Kendaraan', 'Diagnosis'), ('Kendaraan', 'Perawatan'), ('Kendaraan', 'Riwayat'),
        ('Ruang kerja', 'Laporan'), ('Ruang kerja', 'Aktivitas'), ('Ruang kerja', 'Pengaturan'),
    )
    SUBTITLES = {
        'Dashboard': 'Ringkasan operasional bengkel.',
        'Order servis': 'Kelola pekerjaan dari antrean sampai pembayaran.',
        'Data master': 'Pelanggan, kendaraan, mekanik dan paket layanan.',
        'Persediaan': 'Pantau stok dan rencanakan pengadaan.',
        'Diagnosis': 'Cari kendaraan, lalu pilih gejala atau ceritakan keluhannya.',
        'Perawatan': 'Klik Selesaikan pada order yang memakai oli, filter atau rem untuk memperbarui target kategori terkait.',
        'Riwayat': 'Pekerjaan servis dan pembayaran sebelumnya.',
        'Laporan': 'Pendapatan dan produktivitas bengkel.',
        'Aktivitas': 'Jejak perubahan data dan transaksi.',
        'Pengaturan': 'Tema, urutan order dan cadangan data.',
    }

    def __init__(self, repo, path, demo_clock=False):
        theme = repo.preference('theme', 'Dark')
        ctk.set_appearance_mode(theme if theme in ('Dark', 'Light') else 'Dark')
        super().__init__(fg_color=BG)
        self.repo = repo
        self.path = Path(path)
        self.clock = (lambda: datetime.combine(datetime.now().date(), time(10))) if demo_clock else datetime.now
        destination = Path(__file__).resolve().parents[1] / 'output' / self.path.stem
        self.service, self.report = build_services(repo, self.clock, destination)
        self.stock = StockAdvisor(repo, self.clock)
        self.title('Bengkelin | Manajemen Bengkel')
        width = min(1320, self.winfo_screenwidth() - 42)
        height = min(890, self.winfo_screenheight() - 94)
        self.workspace_geometry = f'{width}x{height}'
        self.workspace_state = 'normal'
        self.geometry(self.workspace_geometry)
        self.minsize(1010, 610)
        self.master_selection = 'Pelanggan'
        self.filter_status = 'Semua'
        self.waiting_for = None
        sort = repo.preference('order_sort', self.ORDER_SORTS[0])
        self.order_sort = sort if sort in self.ORDER_SORTS else self.ORDER_SORTS[0]
        self.maintenance_filter = 'Semua'
        self.page = 'Dashboard'
        today = self.clock().date()
        self.period = ((today - timedelta(days=30)).isoformat(), today.isoformat())
        self.notice = None
        self.notice_timeout = None
        self.intro = None
        self.avanza = None
        self.avanza_loading = None
        self.avanza_failed = False
        self.open_showroom()

    def build(self):
        self.clear_notice()
        for child in self.winfo_children():
            child.destroy()
        self.configure(fg_color=BG)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.build_sidebar()

        main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        main.grid(row=0, column=1, sticky='nsew')
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        header = ctk.CTkFrame(main, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', padx=24, pady=(16, 9))
        top = ctk.CTkFrame(header, fg_color='transparent')
        top.pack(side='left')
        self.heading = label(top, '', 30, True)
        self.heading.pack(anchor='w')
        self.subtitle = label(top, '', 13, color=MUTED)
        self.subtitle.pack(anchor='w')
        self.notice = ctk.CTkFrame(header, fg_color=SOFT, corner_radius=10)
        self.notice_text = label(self.notice, '', 11, color=TEXT, wraplength=300, justify='left')
        self.notice_text.pack(padx=10, pady=4)

        scroll_frame = ctk.CTkFrame(main, fg_color=BG, corner_radius=0)
        scroll_frame.grid(row=1, column=0, sticky='nsew')
        scroll_frame.grid_rowconfigure(0, weight=1)
        scroll_frame.grid_columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(scroll_frame, bg=resolved(BG), highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        scroll = scrollbar(scroll_frame, self.canvas.yview)
        scroll.grid(row=0, column=1, sticky='ns', padx=(0, 7), pady=4)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.content = ctk.CTkFrame(self.canvas, fg_color=BG, corner_radius=0)
        window = self.canvas.create_window((0, 0), window=self.content, anchor='nw')
        self.content.bind('<Configure>', lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda event: self.canvas.itemconfigure(window, width=event.width))
        for sequence in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            self.canvas.bind_all(sequence, self.mousewheel)

    def build_sidebar(self):
        nav = ctk.CTkFrame(self, fg_color=NAV, width=205, corner_radius=22)
        nav.grid(row=0, column=0, sticky='ns', padx=(12, 0), pady=12)
        nav.pack_propagate(False)
        brand = ctk.CTkFrame(nav, fg_color='transparent')
        brand.pack(fill='x', padx=16, pady=(20, 19))
        mark = ctk.CTkFrame(brand, fg_color=ACCENT, width=34, height=34, corner_radius=11)
        mark.pack(side='left', padx=(0, 8))
        mark.pack_propagate(False)
        label(mark, '//', 18, True, WHITE, anchor='center').pack(expand=True)
        ctk.CTkLabel(brand, text='Bengkelin.', text_color=WHITE,
                     font=('Bahnschrift', 23, 'bold', 'italic')).pack(side='left')

        group = None
        self.nav_buttons = {}
        for current_group, name in self.NAV_ITEMS:
            if current_group != group:
                group = current_group
                heading = ctk.CTkFrame(nav, fg_color='transparent')
                heading.pack(fill='x', padx=16, pady=(11, 3))
                label(heading, group.upper(), 10, True, '#BBA3AF', height=14).pack(side='left')
                divider = tk.Frame(heading, bg='#684E5E', width=1, height=1, borderwidth=0)
                divider.pack(side='left', fill='x', expand=True, padx=(9, 0))
            item = ctk.CTkButton(
                nav, text=name, command=lambda page=name: self.show(page), height=30,
                corner_radius=10, fg_color='transparent', hover_color=NAV_H, text_color='#E8DCE0',
                anchor='w', font=('Segoe UI', 13),
            )
            if name == 'Pengaturan':
                item.pack(side='bottom', fill='x', padx=(21, 11), pady=12)
            else:
                item.pack(fill='x', padx=(21, 11), pady=1)
            self.nav_buttons[name] = item

    def mousewheel(self, event):
        if isinstance(event.widget, (ttk.Treeview, tk.Text)):
            return
        if event.widget.winfo_toplevel() != self:
            return
        number = getattr(event, 'num', None)
        direction = -1 if number == 4 or (number != 5 and event.delta > 0) else 1
        self.canvas.yview_scroll(direction * 3, 'units')

    def open_showroom(self):
        if self.intro is not None:
            return
        if hasattr(self, 'content'):
            self.workspace_state = self.state()
            if self.workspace_state == 'normal':
                self.workspace_geometry = self.geometry()
        for child in self.winfo_children():
            child.destroy()

        self.clear_notice()
        self.attributes('-fullscreen', True)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.intro = Showroom(self)
        self.intro.grid(row=0, column=0, columnspan=2, sticky='nsew')
        self.bind('<Escape>', self.enter_workspace)
        self.bind('<Return>', self.enter_workspace)

    def enter_workspace(self, _event=None):
        if self.intro is None:
            return
        self.intro.destroy()
        self.intro = None
        self.unbind('<Escape>')
        self.unbind('<Return>')
        self.attributes('-fullscreen', False)
        self.geometry(self.workspace_geometry)
        if self.workspace_state == 'zoomed':
            self.state('zoomed')
        self.build()
        self.show('Dashboard')

    def destroy(self):
        self.clear_notice()
        if self.avanza is not None:
            self.avanza.close()
            self.avanza = None
        super().destroy()

    def set_theme(self, theme):
        self.repo.set_preference('theme', theme)
        ctk.set_appearance_mode(theme)
        self.build()
        self.show(self.page)

    def set_default_order_sort(self, sort):
        self.repo.set_preference('order_sort', sort)
        self.order_sort = sort
        self.notify('Urutan awal order disimpan.')

    def notify(self, text):
        self.clear_notice()
        self.notice_text.configure(text=text)
        self.notice.pack(side='right', padx=(12, 0))
        self.notice_timeout = self.after(6000, self.clear_notice)

    def clear_notice(self):
        if self.notice_timeout is not None:
            self.after_cancel(self.notice_timeout)
            self.notice_timeout = None
        if self.notice is not None and self.notice.winfo_exists():
            self.notice.pack_forget()

    def guard(self, action):
        try:
            return action()
        except (ValueError, KeyError, sqlite3.Error, OSError, RuntimeError) as error:
            messagebox.showerror('Bengkelin', str(error), parent=self)

    def show(self, page):
        if page != 'Order servis':
            self.waiting_for = None
        self.page = page
        self.heading.configure(text=page)
        self.subtitle.configure(text=self.SUBTITLES[page])
        self.canvas.yview_moveto(0)
        for name, item in self.nav_buttons.items():
            item.configure(fg_color=ACCENT if name == page else 'transparent',
                           text_color=WHITE if name == page else '#E8DCE0')
        for child in self.content.winfo_children():
            child.destroy()
        root = ctk.CTkFrame(self.content, fg_color=BG)
        root.pack(fill='both', expand=True, padx=24, pady=(5, 18))
        views = {
            'Dashboard': self.dashboard, 'Order servis': self.workshop, 'Data master': self.master_data,
            'Persediaan': self.inventory, 'Diagnosis': self.diagnosis_view, 'Perawatan': self.maintenance_view,
            'Riwayat': self.history_view, 'Laporan': self.reports, 'Aktivitas': self.activity_view,
            'Pengaturan': self.settings,
        }
        self.guard(lambda: views[page](root))

    def settings(self, root):
        appearance = panel(root)
        appearance.pack(fill='x', pady=(0, 14))
        title(appearance, 'Tampilan')
        controls = ctk.CTkFrame(appearance, fg_color='transparent')
        controls.pack(fill='x', padx=16, pady=(4, 14))
        controls.grid_columnconfigure(1, weight=1)
        themes = {'Gelap': 'Dark', 'Terang': 'Light'}
        active_theme = 'Gelap' if ctk.get_appearance_mode() == 'Dark' else 'Terang'
        label(controls, 'Tema', 13).grid(row=0, column=0, sticky='w', padx=(0, 24), pady=4)
        combo(controls, themes, active_theme, command=lambda value: self.guard(lambda: self.set_theme(themes[value]))
              ).grid(row=0, column=1, sticky='w', pady=4)
        label(controls, 'Urutan awal daftar order', 13).grid(row=1, column=0, sticky='w', padx=(0, 24), pady=4)
        combo(controls, self.ORDER_SORTS, self.repo.preference('order_sort', self.ORDER_SORTS[0]),
              command=lambda value: self.guard(lambda: self.set_default_order_sort(value))
              ).grid(row=1, column=1, sticky='w', pady=4)

        membership = panel(root)
        membership.pack(fill='x', pady=(0, 14))
        title(membership, 'Keanggotaan pelanggan')
        for note in (
            'Reguler mengikuti urutan kedatangan pada tingkat prioritas yang sama.',
            'VIP mendapat diskon keanggotaan dan giliran lebih dulu pada prioritas Normal atau Tinggi yang sama.',
            'Order Darurat selalu didahulukan sesuai waktu masuk. Ubah keanggotaan di Data master → Pelanggan.',
        ):
            label(membership, note, 12, color=MUTED, wraplength=620, justify='left').pack(anchor='w', padx=16, pady=(0, 7))

        database = panel(root)
        database.pack(fill='x', pady=(0, 14))
        title(database, 'Database lokal')
        label(database, str(self.path.resolve()), 12, wraplength=680, justify='left').pack(anchor='w', padx=16)
        label(database, 'Jam operasional 08.00–17.00', 12, color=MUTED).pack(anchor='w', padx=16, pady=6)

        def backup():
            destination = filedialog.asksaveasfilename(
                parent=self, defaultextension='.db', filetypes=[('SQLite database', '*.db')],
                initialfile='bengkelin-backup.db',
            )
            if destination:
                if Path(destination).resolve() == self.path.resolve():
                    raise ValueError('Pilih lokasi berbeda dari database aktif.')
                self.repo.backup(destination)
                self.notify('Cadangan tersimpan di ' + destination)

        button(database, 'Cadangkan database', lambda: self.guard(backup)).pack(anchor='w', padx=16, pady=12)
