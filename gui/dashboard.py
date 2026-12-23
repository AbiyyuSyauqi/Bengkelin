from datetime import timedelta
from collections import Counter
from gui.components import *
from gui.showroom import ShowroomBanner
from models.service_order import ServiceOrder
from models.vehicle import Vehicle
from models.mechanic import Mechanic
from models.part import Part

class DashboardView:
    def dashboard(self, root):
        orders=self.repo.query(ServiceOrder); summary=self.report.summarize(); now=self.clock()
        has_vehicles = bool(self.repo.query(Vehicle))
        order_text = '+ Buat order' if has_vehicles else 'Data kendaraan'
        order_action = self.new_order if has_vehicles else lambda: self.show('Data master')
        ShowroomBanner(root, self, order_text, order_action, self.open_showroom).pack(fill='x', pady=(0, 16))
        status=Counter(o.status for o in orders); maintenance=summary['maintenance_status_current']; due=maintenance.get('Jatuh tempo',0)+maintenance.get('Mendekati',0)
        stats=ctk.CTkFrame(root,fg_color='transparent'); stats.pack(fill='x',pady=(0,16))
        for i,(name,value,sub) in enumerate([('Pendapatan',rupiah(summary['revenue']),'Seluruh pembayaran lunas'),('Antrean aktif',str(status['Antrean']+status['Dikerjakan']),'Menunggu / sedang diservis'),('Stok menipis',str(len(summary['low_stock'])),'Perlu peninjauan persediaan'),('Perawatan',str(due),'Mendekati / jatuh tempo')]):
            stats.grid_columnconfigure(i,weight=1,uniform='metric'); card=panel(stats); card.grid(row=0,column=i,sticky='nsew',padx=(0 if i==0 else 6,0 if i==3 else 6)); label(card,name,12,True,MUTED).pack(anchor='w',padx=14,pady=(14,5)); label(card,value,22,True).pack(anchor='w',padx=14); label(card,sub,11,color=MUTED,wraplength=165,justify='left').pack(anchor='w',padx=14,pady=(5,14))
        graphs=ctk.CTkFrame(root,fg_color='transparent'); graphs.pack(fill='x',pady=(0,16)); graphs.grid_columnconfigure(0,weight=3,uniform='graph'); graphs.grid_columnconfigure(1,weight=2,uniform='graph')
        daily=[]
        for i in range(6,-1,-1):
            d=now.date()-timedelta(days=i); daily.append((d.strftime('%d/%m'),sum(o.payment.amount for o in orders if o.payment and o.payment.paid_at.date()==d)))
        ChartPanel(graphs,'Pendapatan 7 hari terakhir',daily,lambda x:f'{x/1000:.0f} rb').grid(row=0,column=0,sticky='nsew',padx=(0,8))
        ChartPanel(graphs,'Status servis',[(s,status[s]) for s in ('Antrean','Dikerjakan','Selesai','Lunas')]).grid(row=0,column=1,sticky='nsew',padx=(8,0))
        bottom=ctk.CTkFrame(root,fg_color='transparent'); bottom.pack(fill='x'); bottom.grid_columnconfigure(0,weight=3,uniform='bottom'); bottom.grid_columnconfigure(1,weight=2,uniform='bottom')
        recent=panel(bottom); recent.grid(row=0,column=0,sticky='nsew',padx=(0,8)); title(recent,'Order terbaru','Pilih baris dua kali untuk membuka detail.')
        DataTable(recent,[('Order',95),('Kendaraan',100),('Status',94),('Total',95)],[(o.order_id,(o.order_id,o.vehicle.plate,o.status,rupiah(o.total))) for o in sorted(orders,key=lambda o:o.created_at,reverse=True)[:6]],height=5,command=self.order_detail).pack(fill='both',expand=True)
        alerts=panel(bottom); alerts.grid(row=0,column=1,sticky='nsew',padx=(8,0)); title(alerts,'Perlu perhatian','Notifikasi berdasarkan data lokal saat ini.')
        low=self.service.low_stock()
        if not low and not due: label(alerts,'Tidak ada peringatan saat ini.',12,color=MUTED).pack(anchor='w',padx=16,pady=8)
        for p in low[:4]: label(alerts,f'{p.name} · stok {p.stock} / min {p.min_stock}',12,True,wraplength=250,justify='left').pack(anchor='w',padx=16,pady=5)
        if due: label(alerts,f'{due} komponen perlu ditinjau.',12,True).pack(anchor='w',padx=16,pady=5)
        button(alerts,'Buka pusat perawatan',lambda:self.show('Perawatan'),True).pack(fill='x',padx=16,pady=(10,12))
