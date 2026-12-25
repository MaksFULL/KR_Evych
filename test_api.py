"""Інтеграційні тести на окремій тимчасовій базі."""
import json
import threading
import unittest
import tempfile
import sqlite3
from contextlib import closing
from pathlib import Path
from http.client import HTTPConnection
from concurrent.futures import ThreadPoolExecutor
from server import make_server, Handler, FILES
from storage import connect

BASE = dict(name='Молоко', place='Холодильник', unit='мл', qty=900,
            due='2026-12-25', kind='use', lead=2)


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.tmp.name)/'test.db'
        cls.s = make_server(cls.db, 0)
        Handler.log_message = lambda *args: None
        cls.worker = threading.Thread(target=cls.s.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown()
        cls.s.server_close()
        cls.worker.join()
        cls.tmp.cleanup()

    def setUp(self):
        with closing(connect(self.db)) as db, db:
            db.execute('DROP TRIGGER IF EXISTS fail_log')
            db.execute('DELETE FROM events')
            db.execute('DELETE FROM lots')

    def call(self, method='GET', data=None, path='/api/lots', mime='application/json', **headers):
        with closing(HTTPConnection('127.0.0.1',self.s.server_port,timeout=6)) as c:
            body = data if isinstance(data,bytes) else json.dumps(data).encode()
            c.request(method,path,body,{'Content-Type':mime,**headers})
            response = c.getresponse()
            buf = response.read()
            return response.status, json.loads(buf) if 'json' in response.getheader('Content-Type') else buf

    def add(self, **changes):
        code, result = self.call('POST',dict(BASE,**changes))
        self.assertEqual(code,201)
        return result

    def patch(self, action, rev=1, **values):
        return self.call('PATCH',dict(action=action,rev=rev,**values),'/api/lots/1')

    def test_01_empty(self):
        self.assertEqual(self.call(),(200,dict(lots=[],events=[])))

    def test_02_assets(self):
        for path in FILES:
            status, data = self.call(path=path)
            self.assertEqual(status,200)
            self.assertTrue(data)
        self.assertEqual(self.call(path='/home.db')[0],404)

    def test_03_separate_lots(self):
        self.add(due='2026-12-30')
        self.add()
        self.assertEqual([i['id'] for i in self.call()[1]['lots']],[2,1])

    def test_04_dates(self):
        self.add(due='2028-02-29')
        for s in ['2026-02-29','2026-04-31','20261225',None,'2026-12-25T05:00']:
            self.assertEqual(self.call('POST',dict(BASE,due=s))[0],422)

    def test_05_integer_bounds(self):
        self.add(qty=1,lead=0)
        self.add(qty=99999,lead=30)
        for k,x in [('qty',0),('qty',True),('qty',100000),('qty',1.5),('lead',-1),('lead',31)]:
            self.assertEqual(self.call('POST',dict(BASE,**{k:x}))[0],422)

    def test_06_validation(self):
        for item in [[],{},dict(BASE,name='  '),dict(BASE,unit='кг'),dict(BASE,name='а'*81),
                     dict(BASE,kind='unknown'),dict(BASE,place='стіл'),dict(BASE,x=1)]:
            self.assertEqual(self.call('POST',item)[0],422)

    def test_07_preserved_snapshot(self):
        self.add()
        self.assertEqual(self.patch('edit',item=dict(BASE,qty=450))[1]['rev'],2)
        self.assertEqual([e['snapshot']['qty'] for e in self.call()[1]['events']],[450,900])

    def test_08_archive_restore(self):
        self.add()
        self.assertEqual(self.patch('used')[1]['state'],'used')
        self.assertEqual(self.patch('waste',2)[0],422)
        self.assertEqual(self.patch('restore',2)[1]['state'],'active')
        self.assertEqual(self.patch('waste',3)[1]['state'],'waste')

    def test_09_conflict(self):
        self.add()
        self.patch('used')
        self.assertEqual(self.patch('edit',item=BASE)[0],409)
        self.assertEqual(len(self.call()[1]['events']),2)

    def test_10_parallel(self):
        self.add()
        with ThreadPoolExecutor(max_workers=2) as ex:
            codes = sorted(s for s,_ in ex.map(self.patch,['used','waste']))
        self.assertEqual(codes,[200,409])
        self.assertEqual(len(self.call()[1]['events']),2)

    def test_11_atomicity(self):
        self.add()
        with closing(connect(self.db)) as db, db:
            db.execute("""CREATE TRIGGER fail_log BEFORE INSERT ON events
                          BEGIN SELECT RAISE(ABORT, 'test'); END""")
        self.assertEqual(self.patch('used')[0],503)
        rows = self.call()[1]
        self.assertEqual((rows['lots'][0]['state'],len(rows['events'])),('active',1))

    def test_12_format(self):
        self.assertEqual(self.call('POST',b'{')[0],400)
        self.assertEqual(self.call('POST',BASE,mime='text/plain')[0],415)
        self.assertEqual(self.call('POST',b'x'*8193)[0],413)

    def test_13_missing(self):
        self.assertEqual(self.patch('restore')[0],404)

    def test_14_origin(self):
        self.assertEqual(self.call('POST',BASE,Origin='https://example.org')[0],403)

    def test_15_history_limit(self):
        for n in range(101):
            self.add(qty=n+1)
        x = self.call()[1]
        self.assertEqual((len(x['events']),len(x['lots'])),(100,101))
        self.assertEqual(x['events'][-1]['lot_id'],2)

    def test_16_foreign_key(self):
        with closing(connect(self.db)) as db, db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO events(lot_id,rev,action,snapshot) VALUES(4,1,'add','{}')")

if __name__=='__main__':
    unittest.main(verbosity=2)
