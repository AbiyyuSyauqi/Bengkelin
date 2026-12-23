from uuid import uuid4
import re
from tkinter import messagebox
from gui.components import *
from gui.order_form import open_order_form
from models.part import Part
from models.service_order import ServiceOrder
from models.payment import Payment
from services.scheduler import Scheduler

class WorkshopView:
    ORDER_SORTS = ('Terbaru', 'Terlama', 'ID order', 'VIP dahulu', 'Reguler dahulu', 'Prioritas servis')

    def workshop(self, root):
        orders = self.repo.query(ServiceOrder)
        bar = ctk.CTkFrame(root, fg_color='transparent')
        bar.pack(fill='x', pady=(0, 14))
        button(bar, '+ Buat order', self.new_order).pack(side='left')
        button(bar, 'Riwayat kendaraan', lambda: self.show('Riwayat'), secondary=True).pack(side='left', padx=8)

        board = ctk.CTkFrame(root, fg_color='transparent')
        board.pack(fill='x', pady=(0, 14))
        for i, status in enumerate(ServiceOrder.STATUSES):
            board.grid_columnconfigure(i, weight=1, uniform='stage')
            card = panel(board)
            card.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 5, 0 if i == 3 else 5))
            label(card, status, 13, True, MUTED).pack(anchor='w', padx=14, pady=(12, 2))
            label(card, str(sum(order.status == status for order in orders)), 28, True).pack(anchor='w', padx=14)
            button(card, 'Lihat order', lambda value=status: set_status(value), secondary=True).pack(fill='x', padx=12, pady=12)

        box = panel(root)
        box.pack(fill='x')
        heading = ctk.CTkFrame(box, fg_color='transparent')
        heading.pack(fill='x', padx=16, pady=(12, 4))
        label(heading, 'Daftar order', 18, True).pack(side='left')

        filters = ctk.CTkFrame(heading, fg_color='transparent')
        filters.pack(side='right')
        label(filters, 'Status', 12, color=MUTED).pack(side='left', padx=(0, 6))
        status_picker = combo(filters, ('Semua', *ServiceOrder.STATUSES), self.filter_status,
                              command=lambda value: set_status(value))
        status_picker.pack(side='left', padx=(0, 14))
        label(filters, 'Urutkan', 12, color=MUTED).pack(side='left', padx=(0, 6))
        sort_picker = combo(filters, self.ORDER_SORTS, self.order_sort, command=lambda value: set_sort(value))
        sort_picker.pack(side='left')

        columns = [('ID order', 104), ('Plat', 92), ('Keanggotaan', 96), ('Paket servis', 145),
                   ('Prioritas', 77), ('Status', 88), ('Mekanik', 81), ('Total', 90)]
        table = DataTable(box, columns, [], height=10, command=self.order_detail,
                          on_column_sort=lambda: sort_picker.set('Kolom tabel'))
        self.order_table = table
        table.pack(fill='x')

        def refresh():
            sort_picker.set(self.order_sort)
            selected = table.selected()
            visible = [order for order in orders if self.filter_status in ('Semua', order.status)]
            if self.order_sort == 'ID order':
                visible.sort(key=lambda order: [
                    int(part) if i % 2 else part
                    for i, part in enumerate(re.split(r'([0-9]+)', order.order_id.casefold()))
                ])
            elif self.order_sort == 'Prioritas servis':
                visible.sort(key=Scheduler.queue_rank)
            elif self.order_sort in ('VIP dahulu', 'Reguler dahulu'):
                preferred_tier = self.order_sort.split()[0]
                visible.sort(key=lambda order: (order.customer_tier != preferred_tier, order.created_at, order.order_id))
            else:
                visible.sort(key=lambda order: (order.created_at, order.order_id),
                             reverse=self.order_sort == 'Terbaru')
            table.rows = [
                (order.order_id, (order.order_id, order.vehicle.plate, order.customer_tier, order.package.name,
                                  order.priority, order.status, order.mechanic.name if order.mechanic else '—',
                                  rupiah(order.total)))
                for order in visible
            ]
            table.refresh()
            if selected and table.tree.exists(selected):
                table.tree.selection_set(selected)

        def set_status(value):
            self.filter_status = value
            status_picker.set(value)
            refresh()

        def set_sort(value):
            self.order_sort = value
            refresh()

        actions = ctk.CTkFrame(box, fg_color='transparent')
        actions.pack(fill='x', padx=12, pady=(0, 12))
        for text, action in (
            ('Detail', self.order_detail), ('Ubah order', self.edit_order),
            ('Mulai', lambda key: self.change_order(key, 'start')),
            ('Selesaikan', lambda key: self.change_order(key, 'complete')),
            ('Bayar', self.checkout), ('Struk', self.receipt),
        ):
            button(actions, text, lambda fn=action: self.guard(lambda: fn(table.require())),
                   secondary=text not in ('Mulai', 'Bayar'), width=80).pack(side='left', padx=(0, 6))
        refresh()

    def focus_order(self, key):
        tree = self.order_table.tree
        if tree.exists(key):
            tree.selection_set(key)
            tree.focus(key)
            tree.see(key)

    def show_unavailable(self, order, plan):
        dialog = ctk.CTkToplevel(self, fg_color=PANEL)
        dialog.title('Jadwal mekanik')
        dialog.transient(self)
        dialog.geometry('570x410')
        dialog.grab_set()
        dialog.bind('<Escape>', lambda _event: dialog.destroy())
        label(dialog, 'Servis belum bisa dimulai', 21, True).pack(anchor='w', padx=22, pady=(16, 2))
        label(dialog, f'{order.vehicle.plate}   {order.package.name}', 13, True, MUTED).pack(anchor='w', padx=22)
        actions = ctk.CTkFrame(dialog, fg_color='transparent')
        actions.pack(side='bottom', fill='x', padx=22, pady=14)
        button(actions, 'Tutup', dialog.destroy, True, width=86).pack(side='right')
        if hasattr(ctk, 'CTkScrollableFrame'):
            body = ctk.CTkScrollableFrame(dialog, fg_color=PANEL,
                                          scrollbar_button_color=SOFT, scrollbar_button_hover_color=MUTED)
        else:
            body = ctk.CTkFrame(dialog, fg_color=PANEL)
        body.pack(fill='both', expand=True, padx=16, pady=(8, 0))
        paragraph(body, plan.message, 13, TEXT, 480).pack(fill='x', padx=6, pady=(0, 12))

        def locate(related):
            dialog.destroy()
            self.waiting_for = (related.order_id, order.order_id)
            self.filter_status = related.status
            self.show('Order servis')
            self.focus_order(related.order_id)
            self.order_table.tree.focus_set()
            self.update_idletasks()
            self.canvas.yview_moveto(1)

        def manage():
            dialog.destroy()
            self.master_tab('Mekanik')

        if plan.manage_mechanics:
            button(body, 'Buka data mekanik', manage).pack(anchor='w', padx=6)
        for related in plan.related:
            button(body, f'Lihat {related.order_id}   /   {related.status}',
                   lambda job=related: locate(job)).pack(fill='x', padx=6, pady=3)

    def change_order(self, key, action):
        order = self.repo.find(ServiceOrder, key)
        if not order:
            raise ValueError('Order tidak ditemukan.')
        if action == 'start':
            plan = self.service.plan_start(key)
            if not plan.mechanic:
                self.show_unavailable(order, plan)
                return
            parts = [f'{self.repo.find(Part, u.part_id).name} × {u.qty}' for u in order.usages]
            summary = 'Stok yang akan dikurangi\n' + '\n'.join(parts) if parts else 'Tanpa penggunaan komponen.'
            prompt = f'Mulai servis {order.vehicle.plate} bersama {plan.mechanic.name}?\n\n{summary}'
            run, status = self.service.start, 'Dikerjakan'
        else:
            if order.status != 'Dikerjakan':
                raise ValueError('Order harus berstatus Dikerjakan.')
            prompt = f'Tandai pekerjaan {order.order_id} untuk {order.vehicle.plate} sebagai selesai?'
            run, status = self.service.complete, 'Selesai'
        if messagebox.askyesno('Konfirmasi', prompt, parent=self):
            run(key)
            if self.waiting_for and key == self.waiting_for[0] and action == 'complete':
                waiting = self.repo.find(ServiceOrder, self.waiting_for[1])
                self.waiting_for = None
                if waiting and waiting.status == 'Antrean':
                    self.filter_status = 'Antrean'
                    self.show('Order servis')
                    self.focus_order(waiting.order_id)
                    self.notify(f'Pekerjaan selesai. Kembali ke antrean {waiting.vehicle.plate}.')
                    self.update_idletasks()
                    self.canvas.yview_moveto(1)
                    return
            if self.filter_status != 'Semua':
                self.filter_status = status
            self.show('Order servis')
            self.focus_order(key)
            self.notify(f'{order.vehicle.plate} sekarang {status}.')

    def new_order(self, vehicle=None, package=None, notes='', suggestion=None):
        return self.guard(lambda: open_order_form(self, vehicle, package, notes, suggestion))

    def edit_order(self, key):
        order = self.repo.find(ServiceOrder, key)
        if not order:
            raise ValueError('Order tidak ditemukan.')
        open_order_form(self, order=order)

    def order_detail(self,key):
        o=self.repo.find(ServiceOrder,key)
        if not o: return
        d=ctk.CTkToplevel(self,fg_color=PANEL); d.title('Detail '+key); d.geometry('650x570'); d.transient(self)
        label(d,'Order '+key,24,True).pack(anchor='w',padx=22,pady=(20,4)); label(d,f'{o.status}   |   {o.priority}   |   {o.created_at:%d/%m/%Y %H:%M}',13,True,MUTED).pack(anchor='w',padx=22)
        customer = ctk.CTkFrame(d, fg_color='transparent')
        customer.pack(fill='x', padx=22, pady=(7, 4))
        label(customer, f'Pelanggan: {o.customer.name} ({o.customer.customer_id})', 13).pack(side='left')
        badge_color = ('#FBE6ED', '#512B3D') if o.customer_tier == 'VIP' else SOFT
        badge = ctk.CTkFrame(customer, fg_color=badge_color, corner_radius=9)
        badge.pack(side='left', padx=(9, 0))
        label(badge, o.customer_tier, 11, True, ('#952541', '#FFB2C5') if o.customer_tier == 'VIP' else TEXT,
              height=20).pack(padx=8)
        for text in [f'Kendaraan: {o.vehicle.plate}  ·  {o.odometer:,} km',f'Layanan: {o.package.name} · {o.minutes} menit',f'Mekanik: {o.mechanic.name if o.mechanic else "Belum ditentukan"}',f'Keluhan: {o.notes or "—"}',f'Biaya jasa: {rupiah(o.labor)} · Diskon: {o.discount:.0%}']:
            label(d,text,13,wraplength=580,justify='left').pack(anchor='w',padx=22,pady=4)
        table=DataTable(d,[('Komponen',160),('Jumlah',75),('Subtotal',140)],[(p.part_id,(p.part_id,p.qty,rupiah(p.subtotal()))) for p in o.usages],height=4); table.pack(fill='x',padx=12)
        label(d,'Total '+rupiah(o.total),23,True).pack(anchor='e',padx=22,pady=10)
    def checkout(self,key):
        o=self.repo.find(ServiceOrder,key)
        if o.status!='Selesai': raise ValueError('Pembayaran hanya dapat dilakukan pada order Selesai.')
        def save(d):
            self.service.pay(key,Payment(uuid4().hex,int(d['amount']),d['method'],self.clock()))
            try:
                path=self.report.export_receipt(key); self.notify('Pembayaran tercatat. Struk: '+str(path))
            except OSError:
                self.notify('Pembayaran tercatat. Struk belum dapat ditulis; gunakan menu Struk untuk mencoba kembali.')
            if self.filter_status != 'Semua':
                self.filter_status = 'Lunas'
            self.show('Order servis')
            self.focus_order(key)
        FormDialog(self,'Pembayaran '+key,[('amount',f'Total tagihan {rupiah(o.total)}',o.total,None),('method','Metode pembayaran (pencatatan)','Tunai',['Tunai','Transfer','QRIS'])],save)
    def receipt(self,key):
        path=self.report.export_receipt(key); d=ctk.CTkToplevel(self,fg_color=PANEL); d.geometry('540x460'); d.title('Struk pembayaran')
        label(d,'Struk pembayaran',21,True).pack(anchor='w',padx=20,pady=18)
        text=tk.Text(d,bg=resolved(PANEL),fg=resolved(TEXT),font=('Consolas',12),wrap='word',relief='flat'); text.pack(fill='both',expand=True,padx=20,pady=(0,12)); from pathlib import Path
        text.insert('1.0',Path(path).read_text(encoding='utf-8')); text.configure(state='disabled')
        label(d,str(path),10,color=MUTED,wraplength=490).pack(padx=18,pady=8)
    def history_view(self,root):
        box=panel(root); box.pack(fill='x'); title(box,'Riwayat kendaraan','Cari berdasarkan nomor plat; klik dua kali untuk membuka rincian transaksi.')
        orders=sorted(self.repo.query(ServiceOrder),key=lambda x:x.created_at,reverse=True)
        DataTable(box,[('Plat',110),('Order',115),('Tanggal',110),('Pelanggan',145),('Layanan',140),('Status',100),('Total',95)],[(o.order_id,(o.vehicle.plate,o.order_id,o.created_at.strftime('%d/%m/%Y'),o.customer.name,o.package.name,o.status,rupiah(o.total))) for o in orders],height=14,command=self.order_detail).pack(fill='x')
