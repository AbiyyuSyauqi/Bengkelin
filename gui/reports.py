from datetime import timedelta
from gui.components import *
from models.service_order import ServiceOrder

class ReportView:
    def reports(self,root):
        bar=panel(root); bar.pack(fill='x',pady=(0,14)); title(bar,'Rentang laporan','Pendapatan dihitung dari tanggal pembayaran, transaksi dari tanggal dibuat. Status stok dan perawatan adalah kondisi saat ini.')
        row=ctk.CTkFrame(bar,fg_color=PANEL); row.pack(fill='x',padx=16,pady=(0,12)); start=entry(row,self.period[0]); end=entry(row,self.period[1]); label(row,'Dari (YYYY-MM-DD)',12).pack(side='left'); start.pack(side='left',padx=7,ipady=4,fill='x',expand=True); label(row,'Sampai',12).pack(side='left'); end.pack(side='left',padx=7,ipady=4,fill='x',expand=True)
        def apply():
            period=(start.get(),end.get()); self.report.summarize(period); self.period=period; self.show('Laporan')
        button(row,'Terapkan',lambda:self.guard(apply)).pack(side='left',padx=4); button(row,'Ekspor CSV',lambda:self.guard(lambda:self.notify('Laporan: '+self.report.export_csv(self.period))),True).pack(side='left')
        summary=self.report.summarize(self.period); cards=ctk.CTkFrame(root,fg_color='transparent'); cards.pack(fill='x',pady=(0,14))
        for i,(name,val) in enumerate([('Pendapatan',rupiah(summary['revenue'])),('Transaksi dibuat',summary['transactions']),('Pembayaran lunas',summary['paid_orders'])]):
            cards.grid_columnconfigure(i,weight=1,uniform='report'); card=panel(cards); card.grid(row=0,column=i,sticky='nsew',padx=5); label(card,name,12,True,MUTED).pack(anchor='w',padx=14,pady=(14,5)); label(card,str(val),24,True).pack(anchor='w',padx=14,pady=(0,14))
        graphs=ctk.CTkFrame(root,fg_color='transparent'); graphs.pack(fill='x',pady=(0,14)); graphs.grid_columnconfigure(0,weight=1,uniform='r'); graphs.grid_columnconfigure(1,weight=1,uniform='r')
        ChartPanel(graphs,'Status order',[(k,summary['status'].get(k,0)) for k in ServiceOrder.STATUSES]).grid(row=0,column=0,sticky='nsew',padx=(0,7)); ChartPanel(graphs,'Penggunaan komponen',sorted(summary['parts_used'].items(),key=lambda x:-x[1])[:6]).grid(row=0,column=1,sticky='nsew',padx=(7,0))
        box=panel(root); box.pack(fill='x'); title(box,'Rincian operasional')
        rows=[]
        for name,section in [('Mekanik selesai','mechanic_completed'),('Komponen dipakai','parts_used'),('Status perawatan','maintenance_status_current')]:
            for k,v in summary[section].items(): rows.append((section+str(k),(name,k,v)))
        DataTable(box,[('Kategori',170),('Item',200),('Nilai',100)],rows,height=8).pack(fill='x')

    def activity_view(self,root):
        box=panel(root); box.pack(fill='x'); title(box,'Jejak aktivitas','Perubahan order, persediaan dan kilometer kendaraan.')
        rows=[(str(x['id']),(x['created_at'][:16].replace('T',' '),x['event_type'],x['entity_id'],x['description'])) for x in self.repo.activity()]
        DataTable(box,[('Tanggal / waktu',150),('Kategori',95),('ID',125),('Aktivitas',350)],rows,height=15).pack(fill='x')
