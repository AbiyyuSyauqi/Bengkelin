import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from database.repository import Repository
from cli import seed
from models.part import Part
from models.service_order import ServiceOrder
from models.customer import Customer

@unittest.skipUnless(os.environ.get('BENGKELIN_GUI_TEST')=='1','Set BENGKELIN_GUI_TEST=1 untuk tes GUI dengan display.')
class GuiTests(unittest.TestCase):
    def setUp(self):
        from gui.app import BengkelApp
        from gui.toolkit import ctk
        self.ctk=ctk; self.folder=TemporaryDirectory(); self.path=Path(self.folder.name)/'gui.db'; self.repo=Repository(self.path); seed(self.repo)
        from gui.showroom import AvanzaScene
        self.loader = patch.object(AvanzaScene, 'load_async')
        self.loader.start()
        self.addCleanup(self.loader.stop)
        self.app = BengkelApp(self.repo, self.path, demo_clock=True)
        self.app.update()
        self.opened_in_showroom = self.app.intro is not None and bool(self.app.attributes('-fullscreen'))
        self.initial_theme = self.ctk.get_appearance_mode()
        self.app.enter_workspace()
        self.app.report=__import__('cli').build_services(self.repo,self.app.clock,self.folder.name)[1]
        self.errors=[]
        self.app.report_callback_exception=lambda *args:self.errors.append(args)
        self.err=patch('tkinter.messagebox.showerror',side_effect=AssertionError('Dialog kesalahan tak terduga')); self.err.start()
        self.confirm=patch('tkinter.messagebox.askyesno',return_value=True); self.confirm.start(); self.app.update()
    def tearDown(self):
        self.confirm.stop()
        self.err.stop()
        for callback in self.app.tk.splitlist(self.app.tk.call('after', 'info')):
            self.app.after_cancel(callback)
        self.app.destroy()
        self.repo.close()
        self.folder.cleanup()
        self.assertFalse(self.errors)
    def widgets(self,root):
        for w in root.winfo_children():
            yield w
            yield from self.widgets(w)
    def button(self,root,text):
        w=next(w for w in self.widgets(root) if isinstance(w,self.ctk.CTkButton) and w.cget('text')==text); w.invoke(); self.app.update()
    def test_pages_and_theme(self):
        for _,page in self.app.NAV_ITEMS: self.app.show(page); self.app.update()
        self.button(self.app, 'Pengaturan')
        theme = next(w for w in self.widgets(self.app) if isinstance(w, self.ctk.CTkComboBox)
                     and 'Gelap' in w.cget('values'))
        theme.cget('command')('Terang')
        self.app.update()
        self.assertEqual(self.ctk.get_appearance_mode(), 'Light')
        self.assertEqual(self.repo.preference('theme', ''), 'Light')
        sort = next(w for w in self.widgets(self.app) if isinstance(w, self.ctk.CTkComboBox)
                    and 'VIP dahulu' in w.cget('values'))
        sort.cget('command')('Prioritas servis')
        self.assertEqual(self.repo.preference('order_sort', ''), 'Prioritas servis')
        self.assertEqual(self.app.order_sort, 'Prioritas servis')
        self.app.show('Dashboard')
        self.app.update()
    def test_customer_form(self):
        from gui.components import DataTable, FormDialog

        def open_dialog(action, expected_id):
            self.button(self.app, action)
            dialog = next(w for w in self.app.winfo_children() if isinstance(w, FormDialog))
            self.assertEqual(dialog.fields['id'].get(), expected_id)
            self.assertEqual(dialog.fields['id'].cget('state'), 'disabled')
            return dialog

        self.app.show('Data master')
        self.button(open_dialog('+ Tambah data', 'C03'), 'Batal')
        dialog = open_dialog('+ Tambah data', 'C03')
        dialog.fields['name'].insert(0, 'Pengujian GUI')
        dialog.fields['phone'].insert(0, '0812345')
        dialog.fields['type'].set('VIP')
        self.button(dialog, 'Simpan')
        self.assertEqual(self.repo.find(Customer, 'C03').tier, 'VIP')
        table = next(w for w in self.widgets(self.app) if isinstance(w, DataTable))
        table.tree.selection_set('C03')
        dialog = open_dialog('Ubah data', 'C03')
        dialog.fields['name'].delete(0, 'end')
        dialog.fields['name'].insert(0, 'Nama baru')
        self.button(dialog, 'Simpan')
        self.assertEqual(self.repo.find(Customer, 'C03').name, 'Nama baru')
        self.button(open_dialog('+ Tambah data', 'C04'), 'Batal')
    def test_order_gui(self):
        from gui.components import DataTable,FormDialog
        self.app.show('Order servis'); self.button(self.app,'+ Buat order'); dlg=next(w for w in self.app.winfo_children() if isinstance(w,self.ctk.CTkToplevel)); combos=[w for w in self.widgets(dlg) if isinstance(w,self.ctk.CTkComboBox)]
        combos[0].set(next(v for v in combos[0].cget('values') if v.startswith('L 1002 BB'))); combos[1].set(next(v for v in combos[1].cget('values') if v.startswith('SERVIS'))); combos[-1].set(next(v for v in combos[-1].cget('values') if v.startswith('OLI')))
        entries=[w for w in self.widgets(dlg) if isinstance(w,self.ctk.CTkEntry)]; entries[0].delete(0,'end'); entries[0].insert(0,'20000'); entries[-1].delete(0,'end'); entries[-1].insert(0,'2')
        self.button(dlg,'+ Tambahkan komponen'); self.button(dlg,'Buat order'); o=self.repo.query(ServiceOrder)[0]; self.assertEqual(o.total,225000)
        def select():
            t=next(w for w in self.widgets(self.app) if isinstance(w,DataTable)); t.tree.selection_set(o.order_id)
        select(); self.button(self.app,'Mulai'); self.assertEqual(self.repo.find(Part,'OLI').stock,3)
        select(); self.button(self.app,'Selesaikan'); select(); self.button(self.app,'Bayar'); dlg=next(w for w in self.app.winfo_children() if isinstance(w,FormDialog)); self.button(dlg,'Simpan'); self.assertEqual(self.repo.find(ServiceOrder,o.order_id).status,'Lunas')
        self.assertTrue(list(Path(self.folder.name).glob('struk_*.txt')))

    def test_order_list_sort_filter_and_detail_membership(self):
        from gui.components import DataTable

        for key, plate, priority in [('SRV-2', 'L 1001 AA', 'Darurat'), ('SRV-10', 'L 1002 BB', 'Normal')]:
            self.app.service.create_order({
                'order_id': key, 'plate': plate, 'package_id': 'SERVIS', 'priority': priority
            })
        self.app.show('Order servis')
        table = next(w for w in self.widgets(self.app) if isinstance(w, DataTable))
        pickers = [w for w in self.widgets(self.app) if isinstance(w, self.ctk.CTkComboBox)]
        status, sort = pickers
        status.cget('command')('Selesai')
        self.assertEqual(table.tree.get_children(), ())
        status.cget('command')('Antrean')
        sort.cget('command')('ID order')
        self.assertEqual(table.tree.get_children(), ('SRV-2', 'SRV-10'))
        sort.cget('command')('VIP dahulu')
        self.assertEqual(table.tree.get_children(), ('SRV-10', 'SRV-2'))
        sort.cget('command')('Reguler dahulu')
        self.assertEqual(table.tree.get_children(), ('SRV-2', 'SRV-10'))
        sort.cget('command')('Prioritas servis')
        self.assertEqual(table.tree.get_children(), ('SRV-2', 'SRV-10'))
        table.sort(2)
        self.assertEqual(sort.get(), 'Kolom tabel')
        table.tree.selection_set('SRV-10')
        self.button(self.app, 'Detail')
        dialog = next(w for w in self.app.winfo_children() if isinstance(w, self.ctk.CTkToplevel))
        labels = [w.cget('text') for w in self.widgets(dialog) if isinstance(w, self.ctk.CTkLabel)]
        self.assertIn('VIP', labels)

    def test_inventory_restock(self):
        from gui.components import DataTable,FormDialog
        self.app.show('Persediaan'); table=next(w for w in self.widgets(self.app) if isinstance(w,DataTable)); table.tree.selection_set('OLI'); self.button(self.app,'Restok'); dlg=next(w for w in self.app.winfo_children() if isinstance(w,FormDialog)); dlg.fields['qty'].delete(0,'end'); dlg.fields['qty'].insert(0,'3'); self.button(dlg,'Simpan'); self.assertEqual(self.repo.find(Part,'OLI').stock,8)

    def test_diagnosis_search_opens_prefilled_order(self):
        from gui.diagnosis import DiagnosisPanel

        self.app.show('Diagnosis')
        diagnosis = next(w for w in self.widgets(self.app) if isinstance(w, DiagnosisPanel))
        table = diagnosis.vehicle_table
        table.search.insert(0, 'l1002bb')
        table.refresh()
        self.assertEqual(table.tree.get_children(), ('L 1002 BB',))
        table.tree.selection_set('L 1002 BB')
        self.app.update()
        self.assertEqual(diagnosis.vehicle.plate, 'L 1002 BB')
        self.assertNotIn('Rantai & sproket', diagnosis.area_picker.cget('values'))
        diagnosis.area_picker.set('Rem')
        diagnosis.change_area('Rem')
        diagnosis.add_symptom('rem berdecit')
        diagnosis.add_symptom('pengereman lemah')
        labels = [w.cget('text') for w in self.widgets(diagnosis.output) if isinstance(w, self.ctk.CTkLabel)]
        self.assertIn('Kampas rem aus atau gangguan sistem rem', labels)
        self.button(diagnosis, 'Buat order · REM')
        dialog = next(w for w in self.app.winfo_children() if isinstance(w, self.ctk.CTkToplevel))
        pickers = [w for w in self.widgets(dialog) if isinstance(w, self.ctk.CTkComboBox)]
        self.assertTrue(pickers[0].get().startswith('L 1002 BB'))
        self.assertTrue(pickers[1].get().startswith('REM | '))
        self.assertEqual(dialog.chosen, {'REM': 1})
        self.assertEqual(dialog.fields['priority'].get(), 'Normal')
        self.assertIn('40.000 km', dialog.schedule.cget('text'))
        self.assertEqual(dialog.create_or_quote(False).total, 175500)
        self.button(dialog, 'Hapus')
        self.assertEqual(dialog.chosen, {})
        self.assertIn('Target tetap', dialog.schedule.cget('text'))
        self.assertEqual(dialog.create_or_quote(False).total, 108000)
        self.button(dialog, '+ Tambahkan komponen')
        self.assertEqual(dialog.chosen, {'REM': 1})
        self.assertEqual(self.repo.find(Part, 'REM').stock, 4)
        self.assertFalse(self.repo.query(ServiceOrder))
        self.button(dialog, 'Batal')
        self.button(diagnosis, 'Ganti kendaraan')
        table.search.insert(0, 'reguler')
        table.refresh()
        self.assertEqual(table.tree.get_children(), ('L 1001 AA',))
        table.tree.selection_set('L 1001 AA')
        self.app.update()
        self.assertIn('Rantai & sproket', diagnosis.area_picker.cget('values'))
        self.assertFalse(diagnosis.selected)

    def test_unavailable_mechanic_can_locate_job_and_resume(self):
        service = self.app.service
        for key, plate in [('FIRST', 'L 1001 AA'), ('NEXT', 'L 1002 BB')]:
            service.create_order(dict(plate=plate, package_id='LISTRIK', order_id=key))
            if key == 'FIRST':
                service.start(key)
        self.app.show('Order servis')
        self.app.focus_order('NEXT')
        self.button(self.app, 'Mulai')
        dialog = next(w for w in self.app.winfo_children() if isinstance(w, self.ctk.CTkToplevel))
        self.button(dialog, 'Lihat FIRST   /   Dikerjakan')
        self.assertEqual(self.app.order_table.selected(), 'FIRST')
        self.button(self.app, 'Selesaikan')
        self.assertEqual(self.app.order_table.selected(), 'NEXT')
        self.assertEqual(self.app.filter_status, 'Antrean')
        self.button(self.app, 'Mulai')
        self.assertEqual(self.repo.find(ServiceOrder, 'NEXT').status, 'Dikerjakan')

    def test_edit_waiting_order_and_unavailable_component(self):
        from gui.order_form import OrderForm
        self.app.new_order('L 1002 BB', 'LISTRIK', 'Starter berat', suggestion='AKI-01')
        self.app.update()
        dialog = next(w for w in self.app.winfo_children() if isinstance(w, OrderForm))
        self.assertFalse(dialog.chosen)
        self.assertIn('AKI-01', dialog.hint.cget('text'))
        self.button(dialog, 'Buat order')
        key = self.app.order_table.selected()
        self.button(self.app, 'Ubah order')
        dialog = next(w for w in self.app.winfo_children() if isinstance(w, OrderForm))
        dialog.fields['priority'].set('Tinggi')
        dialog.picker.set(next(k for k in dialog.part_labels if k.startswith('OLI |')))
        self.button(dialog, '+ Tambahkan komponen')
        self.button(dialog, 'Simpan perubahan')
        saved = self.repo.find(ServiceOrder, key)
        self.assertEqual(saved.priority, 'Tinggi')
        self.assertEqual(saved.notes, 'Starter berat')
        self.assertEqual(saved.usages[0].part_id, 'OLI')
        self.assertEqual(self.repo.find(Part, 'OLI').stock, 5)

    @patch.dict(os.environ, {'GEMINI_API_KEY': 'fake-test-key'})
    def test_gemini_routes_complaint_into_local_result(self):
        import io
        import json
        from time import monotonic, sleep
        from gui.diagnosis import DiagnosisPanel

        self.app.show('Diagnosis')
        diagnosis = next(w for w in self.widgets(self.app) if isinstance(w, DiagnosisPanel))
        diagnosis.change_vehicle('L 1001 AA')
        complaint = 'Waktu dipencet starter susah hidup, lampunya temaram.'
        diagnosis.complaint.insert('1.0', complaint)
        answer = {
            'symptoms': ['sulit starter', 'lampu redup'],
            'explanation': 'Lampu redup saat starter bekerja bisa menandakan tegangan turun.',
            'possible_causes': 'Aki mungkin lemah atau sambungan terminal terganggu.',
            'next_steps': 'Minta mekanik menguji aki dan memeriksa terminalnya.',
        }
        payload = {
            'candidates': [{
                'finishReason': 'STOP',
                'content': {'parts': [{'text': json.dumps(answer)}]},
            }]
        }
        with patch('services.gemini_classifier.urlopen', return_value=io.BytesIO(json.dumps(payload).encode())) as request:
            diagnosis.analyze()
            deadline = monotonic() + 3
            while diagnosis.poll_id is not None and monotonic() < deadline:
                self.app.update()
                sleep(.01)
        self.assertIsNone(diagnosis.poll_id)
        self.assertEqual(diagnosis.area_picker.get(), 'Starter & kelistrikan')
        self.assertEqual(diagnosis.selected, {'sulit starter', 'lampu redup'})
        labels = [w.cget('text') for w in self.widgets(diagnosis.output) if isinstance(w, self.ctk.CTkLabel)]
        for key in ('explanation', 'possible_causes', 'next_steps'):
            self.assertIn(answer[key], labels)
        self.assertIn('Aki lemah atau koneksi aki bermasalah', labels)
        sent = request.call_args.args[0]
        body = json.loads(sent.data)
        context = json.loads(body['contents'][0]['parts'][0]['text'])
        self.assertEqual(context, {'jenis_kendaraan': 'motor', 'keluhan': complaint})
        self.assertEqual(sent.get_header('X-goog-api-key'), 'fake-test-key')
        self.assertNotIn('fake-test-key', sent.full_url)
        self.assertNotIn('fake-test-key', str(body))
        self.assertFalse(hasattr(diagnosis.ai, 'api_key'))
        self.repo.register(Part('AKI-01', 1, 250000, 0, 'Aki kendaraan'))
        self.button(diagnosis, 'Buat order · LISTRIK')
        dialog = next(w for w in self.app.winfo_children() if isinstance(w, self.ctk.CTkToplevel))
        self.assertEqual(dialog.chosen, {'AKI-01': 1})
        self.assertEqual(dialog.fields['notes'].get(), complaint)
        self.button(dialog, 'Batal')
        diagnosis.complaint.insert('end', ' Ada gejala lain.')
        self.app.update()
        self.assertFalse(diagnosis.showing_analysis)
        self.assertFalse(diagnosis.selected)

    def test_ai_outside_catalog_still_shows_feedback_without_order(self):
        from gui.diagnosis import DiagnosisPanel
        from services.gemini_classifier import ComplaintAnalysis

        self.app.show('Diagnosis')
        panel = next(w for w in self.widgets(self.app) if isinstance(w, DiagnosisPanel))
        panel.change_vehicle('L 1001 AA')
        result = ComplaintAnalysis((), 'Embun hanya muncul pada kaca bagian dalam.',
                                   'Kelembapan kabin mungkin meningkat.', 'Kapan embun mulai muncul?')
        panel.render_results((), [], 'Kaca sering berembun.', result)
        labels = [w.cget('text') for w in self.widgets(panel.output) if isinstance(w, self.ctk.CTkLabel)]
        self.assertIn(result.explanation, labels)
        self.assertIn(result.next_steps, labels)
        self.assertFalse(any(isinstance(w, self.ctk.CTkButton) for w in self.widgets(panel.output)))

    @patch.dict(os.environ, {'GEMINI_API_KEY': ''})
    @patch('services.gemini_classifier.GeminiClassifier._GeminiClassifier__windows_key', return_value='')
    def test_no_ai_key_prompt_and_manual_diagnosis_available(self, _load):
        from gui.diagnosis import DiagnosisPanel

        for page in ('Pengaturan', 'Diagnosis'):
            self.app.show(page)
            self.app.update()
            captions = [w.cget('text').lower() for w in self.widgets(self.app.content)
                        if isinstance(w, (self.ctk.CTkLabel, self.ctk.CTkButton))]
            self.assertFalse(any('kunci api' in name for name in captions))
        panel = next(w for w in self.widgets(self.app) if isinstance(w, DiagnosisPanel))
        panel.change_vehicle('L 1001 AA')
        self.assertEqual(panel.analyze_button.cget('state'), 'disabled')
        panel.area_picker.set('Rem')
        panel.change_area('Rem')
        panel.add_symptom('rem berdecit')
        self.assertIn('rem berdecit', panel.selected)

    def test_maintenance_explains_schedule_and_keeps_filter(self):
        from gui.components import DataTable

        order = self.app.service.create_order(dict(plate='L 1002 BB', package_id='SERVIS', parts={'OLI': 1}))
        self.app.service.start(order.order_id)
        self.app.service.complete(order.order_id)
        self.app.service.update_odometer('L 1002 BB', 30500)
        self.app.show('Perawatan')
        self.app.update()
        picker = next(w for w in self.widgets(self.app.content) if isinstance(w, self.ctk.CTkComboBox))
        picker.cget('command')('Jatuh tempo')
        self.app.update()
        table = next(w for w in self.widgets(self.app.content) if isinstance(w, DataTable))
        self.assertEqual(len(table.rows), 1)
        row = table.rows[0][1]
        self.assertEqual(row[2:6], ('Jatuh tempo', 'Lewat 500 km', '30.500', '30.000'))
        self.assertEqual(row[-1], '-500')
        labels = [w.cget('text') for w in self.widgets(self.app.content) if isinstance(w, self.ctk.CTkLabel)]
        self.assertTrue(any('14 hari' in value and '10%' in value for value in labels))
        self.assertTrue(any('dikurangi' in value for value in labels))

    def test_fullscreen_showroom_and_back_to_dashboard(self):
        from types import SimpleNamespace
        from tkinter import Button

        self.assertTrue(self.opened_in_showroom)
        self.assertEqual(self.initial_theme, 'Dark')
        self.assertEqual(self.app.page, 'Dashboard')
        self.assertFalse(self.app.attributes('-fullscreen'))
        self.button(self.app, 'Lihat mobil 3D')
        showroom = self.app.intro
        self.assertTrue(self.app.attributes('-fullscreen'))
        before = showroom.yaw, showroom.pitch, showroom.zoom
        showroom.start_drag(SimpleNamespace(x=120, y=160))
        showroom.drag(SimpleNamespace(x=165, y=182))
        showroom.change_zoom(.2)
        self.assertNotEqual((showroom.yaw, showroom.pitch, showroom.zoom), before)
        self.button(showroom, 'Atur ulang')
        self.assertEqual((showroom.yaw, showroom.pitch, showroom.zoom), before)
        brand = next(w for w in self.widgets(showroom) if isinstance(w, Button) and w.cget('text') == 'Bengkelin.')
        brand.invoke()
        self.app.update()
        self.assertIsNone(self.app.intro)
        self.assertEqual(self.app.page, 'Dashboard')
        self.assertFalse(self.app.attributes('-fullscreen'))
