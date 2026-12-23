from gui.components import *
from models.customer import Customer, RegularCustomer, VIPCustomer
from models.vehicle import Vehicle, Car, Motorcycle
from models.mechanic import Mechanic
from models.part import Part
from models.service_package import ServicePackage
from models.service_order import ServiceOrder

class MasterView:
    def master_data(self,root):
        tabs=ctk.CTkFrame(root,fg_color='transparent'); tabs.pack(fill='x',pady=(0,12))
        for name in ('Pelanggan','Kendaraan','Mekanik','Paket servis'):
            button(tabs,name,lambda n=name:self.master_tab(n),self.master_selection!=name).pack(side='left',padx=(0,8))
        data=panel(root); data.pack(fill='both'); name=self.master_selection
        title(data,name,'Kelola data master, klik judul kolom untuk mengurutkan.')
        cls,cols,rows=self.master_rows(name)
        table=DataTable(data,cols,rows,height=13); table.pack(fill='both',expand=True)
        bar=ctk.CTkFrame(data,fg_color='transparent'); bar.pack(fill='x',padx=12,pady=(0,12))
        button(bar,'+ Tambah data',lambda:self.master_form(name)).pack(side='left',padx=(0,8))
        button(bar,'Ubah data',lambda:self.guard(lambda:self.master_form(name,table.require())),True).pack(side='left',padx=4)
        if name=='Kendaraan': button(bar,'Update kilometer',lambda:self.guard(lambda:self.odometer(table.require())),True).pack(side='left',padx=4)
        if name=='Mekanik': button(bar,'Ubah status aktif',lambda:self.guard(lambda:self.toggle_mechanic(table.require())),True).pack(side='left',padx=4)
    def master_tab(self,name): self.master_selection=name; self.show('Data master')
    def master_rows(self,name):
        if name=='Pelanggan':
            cls=Customer; cols=[('ID pelanggan',100),('Nama',220),('Telepon',150),('Tipe',100),('Diskon',80)]; rows=[(x.customer_id,(x.customer_id,x.name,x.phone,x.tier,f'{x.discount_rate():.0%}')) for x in self.repo.query(cls)]
        elif name=='Kendaraan':
            cls=Vehicle; cols=[('Nomor plat',125),('Jenis',100),('Kilometer',110),('ID pelanggan',110),('Pemilik',180)]; rows=[(x.plate,(x.plate,'Mobil' if isinstance(x,Car) else 'Motor',f'{x.odometer:,}',x.customer_id,self.repo.find(Customer,x.customer_id).name)) for x in self.repo.query(cls)]
        elif name=='Mekanik':
            cls=Mechanic; active={o.mechanic.mechanic_id for o in self.repo.query(ServiceOrder) if o.mechanic and o.status=='Dikerjakan'}; cols=[('ID mekanik',95),('Nama',140),('Keahlian',240),('Kondisi',140)]; rows=[(x.mechanic_id,(x.mechanic_id,x.name,', '.join(sorted(x.skills)),'Tidak aktif' if not x.active else 'Sedang bekerja' if x.mechanic_id in active else 'Tersedia')) for x in self.repo.query(cls)]
        else:
            cls=ServicePackage; cols=[('Kode paket',105),('Nama layanan',200),('Tarif dasar',130),('Menit',80),('Keahlian',130)]; rows=[(x.package_id,(x.package_id,x.name,rupiah(x.base_price),x.base_minutes,x.skill)) for x in self.repo.query(cls)]
        return cls,cols,rows
    def customer_form(self, key=None):
        old = self.repo.find(Customer, key) if key else None
        fields = [
            ('id', 'ID pelanggan' if key else 'ID pelanggan (otomatis)', key or self.repo.next_customer_id(), None),
            ('name', 'Nama', old.name if old else '', None),
            ('phone', 'Telepon', old.phone if old else '', None),
            ('type', 'Keanggotaan', old.tier if old else 'Reguler', ['Reguler', 'VIP']),
        ]

        def save(data):
            name, phone = data['name'], data['phone']
            vip = data['type'] == 'VIP'
            if key:
                rate = old.discount_rate() if isinstance(old, VIPCustomer) else 0.1
                customer = VIPCustomer(key, name, phone, rate) if vip else RegularCustomer(key, name, phone)
                with self.repo.transaction():
                    self.repo.save(customer)
                    self.repo.log('MASTER', key, 'Pelanggan diperbarui', self.clock())
            else:
                customer = self.repo.register_customer(name, phone, vip=vip)
            self.show('Data master')
            self.notify(f'Pelanggan {customer.customer_id} berhasil disimpan.')

        dialog = FormDialog(self, 'Ubah pelanggan' if key else 'Tambah pelanggan', fields, save)
        dialog.fields['id'].configure(state='disabled')
        dialog.after_idle(dialog.fields['name'].focus_set)

    def master_form(self,name,key=None):
        if name == 'Pelanggan':
            return self.customer_form(key)
        cls,_,_=self.master_rows(name); old=self.repo.find(cls,key) if key else None
        if name=='Kendaraan':
            customers={f'{c.customer_id} | {c.name}':c.customer_id for c in self.repo.query(Customer)}
            if not customers: raise ValueError('Daftarkan pelanggan terlebih dahulu.')
            fields=[('id','Nomor plat',key or '',None),('type','Jenis kendaraan','Mobil' if isinstance(old,Car) else 'Motor',['Mobil','Motor']),('km','Kilometer',old.odometer if old else 0,None),('owner','Pemilik',next((k for k,v in customers.items() if old and v==old.customer_id),None),list(customers))]
            def create(d):
                if old and (customers[d['owner']]!=old.customer_id or d['type']!=('Mobil' if isinstance(old,Car) else 'Motor')): raise ValueError('Jenis dan pemilik kendaraan terdaftar tidak dapat diubah untuk menjaga riwayat.')
                if old and int(d['km'])<old.odometer: raise ValueError('Kilometer tidak boleh turun.')
                return (Car if d['type']=='Mobil' else Motorcycle)(d['id'],int(d['km']),customers[d['owner']])
        elif name=='Mekanik':
            fields=[('id','ID mekanik',key or '',None),('name','Nama mekanik',old.name if old else '',None),('skills','Keahlian (pisahkan dengan koma)',', '.join(sorted(old.skills)) if old else '',None),('active','Status','Aktif' if not old or old.active else 'Tidak aktif',['Aktif','Tidak aktif'])]
            create=lambda d:Mechanic(d['id'],d['skills'].split(','),d['active']=='Aktif',d['name'])
        else:
            fields=[('id','ID paket',key or '',None),('name','Nama layanan',old.name if old else '',None),('price','Biaya dasar (rupiah)',old.base_price if old else 0,None),('minutes','Durasi dasar (menit)',old.base_minutes if old else 30,None),('skill','Keahlian yang diperlukan',old.skill if old else '',None)]
            create=lambda d:ServicePackage(d['id'],int(d['price']),int(d['minutes']),d['skill'],d['name'])
        def save(d):
            if key and d['id']!=key: raise ValueError('ID data terdaftar tidak dapat diubah.')
            if not d['id']: raise ValueError('ID wajib diisi.')
            entity=create(d)
            if key:
                with self.repo.transaction():
                    self.repo.save(entity); self.repo.log('MASTER',key,f'{name} diperbarui',self.clock())
            else: self.repo.register(entity)
            self.notify('Data berhasil disimpan.'); self.show('Data master')
        FormDialog(self,('Ubah ' if key else 'Tambah ')+name.lower(),fields,save)
    def odometer(self,plate):
        v=self.repo.find(Vehicle,plate)
        def save(d): self.service.update_odometer(plate,int(d['km'])); self.notify('Kilometer diperbarui.'); self.show(self.page)
        FormDialog(self,'Perbarui kilometer',[('km',f'{plate} · kilometer saat ini {v.odometer:,}',v.odometer,None)],save)
    def toggle_mechanic(self,key):
        m=self.repo.find(Mechanic,key); m.set_active(not m.active); self.repo.save(m); self.notify('Status mekanik diperbarui.'); self.show('Data master')
    def inventory(self,root):
        parts=self.repo.query(Part); box=panel(root); box.pack(fill='x',pady=(0,16)); title(box,'Persediaan suku cadang','Kategori komponen terpisah dari ID dan digunakan pada prediksi perawatan.')
        table=DataTable(box,[('Kode part',90),('Nama',170),('Kategori',95),('Stok',65),('Min.',60),('Harga',100),('Status',100)],[(p.part_id,(p.part_id,p.name,p.category,p.stock,p.min_stock,rupiah(p.price),'Habis' if not p.stock else 'Menipis' if p.low_stock() else 'Aman')) for p in parts],height=8); table.pack(fill='x')
        bar=ctk.CTkFrame(box,fg_color='transparent'); bar.pack(fill='x',padx=12,pady=(0,14))
        button(bar,'+ Tambah part',lambda:self.part_form()).pack(side='left',padx=(0,6)); button(bar,'Ubah data',lambda:self.guard(lambda:self.part_form(table.require())),True).pack(side='left',padx=6); button(bar,'Restok',lambda:self.guard(lambda:self.restock(table.require())),True).pack(side='left',padx=6)
        adv=panel(root); adv.pack(fill='x'); title(adv,'Rekomendasi restok','Rata-rata pemakaian 30 hari × lead time 7 hari + stok minimum. Bukan model ML.')
        rec=self.stock.recommendations(); DataTable(adv,[('Komponen',160),('Terpakai 30 hari',130),('Rata-rata/hari',110),('Target stok',95),('Saran beli',95),('Estimasi habis',120)],[(x['part'].part_id,(x['part'].name,x['used'],f"{x['daily']:.2f}",x['target'],x['quantity'],f"{x['coverage']:.1f} hari" if x['coverage'] is not None else 'Belum ada data')) for x in rec],height=6).pack(fill='x')
    def part_form(self,key=None):
        old=self.repo.find(Part,key) if key else None
        fields=[('id','ID suku cadang',key or '',None),('name','Nama komponen',old.name if old else '',None),('category','Kategori perawatan',old.category if old else 'LAINNYA',['OLI','FILTER','REM','LAINNYA']),('stock','Stok awal (unit)',old.stock if old else 0,None),('price','Harga satuan (rupiah)',old.price if old else 0,None),('min','Batas stok minimum',old.min_stock if old else 2,None)]
        def save(d):
            if old and (d['id']!=key or int(d['stock'])!=old.stock): raise ValueError('ID dan stok terdaftar tidak dapat diubah di formulir ini; gunakan Restok.')
            p=Part(d['id'],int(d['stock']),int(d['price']),int(d['min']),d['name'],d['category'])
            if old:
                with self.repo.transaction():
                    self.repo.save(p); self.repo.log('MASTER',p.part_id,'Data suku cadang diperbarui',self.clock())
            else: self.repo.register(p)
            self.notify('Suku cadang disimpan.'); self.show('Persediaan')
        FormDialog(self,'Data suku cadang',fields,save)
    def restock(self,key):
        p=self.repo.find(Part,key)
        def save(d):
            with self.repo.transaction():
                item=self.repo.find(Part,key); item.restock(int(d['qty'])); self.repo.save(item); self.repo.log('STOCK',key,f"+{int(d['qty'])} unit (restok)",self.clock())
            self.notify('Stok berhasil ditambahkan.'); self.show('Persediaan')
        FormDialog(self,'Restok '+p.name,[('qty',f'Stok saat ini: {p.stock} unit · tambah jumlah',1,None)],save)
