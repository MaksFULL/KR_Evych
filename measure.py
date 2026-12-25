"""Перевірка впливу індексу на вибірку найближчих 20 партій."""
import sqlite3,sys,platform,statistics,time,json
from datetime import date, timedelta
from tempfile import TemporaryDirectory
from storage import ROOT, init, connect, change
from pathlib import Path
from contextlib import closing
from server import make_server, Handler
from http.client import HTTPConnection
import threading

query = """SELECT id,due FROM lots WHERE state='active'
           AND due>=? ORDER BY due,id LIMIT 20"""
with TemporaryDirectory() as tmp:
    path = Path(tmp)/'inventory.db'
    init(path)
    print(sys.version.split()[0], sqlite3.sqlite_version, platform.system(),platform.machine())
    with closing(connect(path)) as db, db:
        for n in [100,1000,10000]:
            db.execute('DELETE FROM lots')
            db.execute('DROP INDEX IF EXISTS by_due')
            db.executemany("""INSERT INTO lots(name,place,qty,unit,kind,due,lead,state)
                VALUES('Тест','Комора',1,'шт.','best',?,2,?)""",
                [((date(2026,1,1)+timedelta(days=(i*37)%365)).isoformat(),
                  'used' if i%4==0 else 'active') for i in range(n)])
            db.commit()
            for index in [False, True]:
                if index:
                    db.execute('CREATE INDEX by_due ON lots(state,due,id)')
                print(n,index,[r[3] for r in db.execute('EXPLAIN QUERY PLAN '+query+(' ' if index else ''),('2026-07-01',))])
                def fetch():
                    return [tuple(x) for x in db.execute(query,('2026-07-01',))]
                for _ in range(10): result = fetch()
                if not index: ref = result
                assert ref==result and len(result)==20
                times=[]
                for _ in range(101):
                    start = time.perf_counter_ns()
                    fetch()
                    times.append((time.perf_counter_ns()-start)/1000)
                print('median_us',statistics.median(times),'p95_us',sorted(times)[95])
    with make_server(Path(tmp)/'demo.db',0,True) as s:
        Handler.log_message=lambda *args:None
        threading.Thread(target=s.serve_forever,daemon=True).start()
        with closing(HTTPConnection('127.0.0.1',s.server_port)) as c:
            c.request('GET','/api/lots')
            res=c.getresponse()
            body=res.read()
            print('GET /api/lots',res.status,len(body),'bytes')
            (ROOT/'evidence'/'demo.json').write_text(json.dumps(json.loads(body),indent=2,ensure_ascii=False),encoding='utf8')
        s.shutdown()
