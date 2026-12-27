"""Rebuild the synthetic analytical store. Publish only after reconciliation."""
from pathlib import Path
from math import sin, pi
from random import Random
from tempfile import TemporaryDirectory
import sqlite3

DB = Path(__file__).with_name('data.db')
SEED = 628
MONTHS = [f'{2024+i//12}-{1+i%12:02}' for i in range(36)]
DIM = {
    'locations': ('location_id', ['North Campus', 'Lakeside', 'East Pavilion']),
    'service_lines': ('service_line_id', ['Surgery', 'Cardiology', 'Neurology', 'Orthopedics', 'Medicine']),
    'cost_centers': ('cost_center_id', ['Acute care', 'Day care', 'Diagnostics', 'Recovery', 'Outpatient', 'Procedures', 'Observation', 'Rehabilitation']),
    'supply_categories': ('supply_category_id', ['Surgical kits', 'Gloves', 'Dressings', 'Syringes', 'Gowns', 'Test kits', 'Catheters', 'Masks', 'Tubing', 'Disinfectants'])
}
PRICE = [145, .32, 2.5, 1.1, 5, 18, 24, .4, 4, 3]
USAGE = [1, 12, 3, 6, 2, 1.5, .8, 5, 2, 2]
KEY = 'period,location_id,service_line_id,cost_center_id'
MONEY = 'recovery_amount labor_expense other_operating_expense net_revenue budget_revenue budget_expense budget_supply_expense'.split()
DEFINITIONS = [
    ('total_expense','labor_expense + other_operating_expense + supply_expense','USD','Operating expense','Includes all supply categories'),
    ('contribution_margin','net_revenue + recovery_amount - total_expense','USD','Operating surplus','Simplified cost allocation'),
    ('contribution_margin_rate','contribution_margin / (net_revenue + recovery_amount)','fraction','Surplus share','Positive denominator required'),
    ('ebitda_proxy','contribution_margin','USD','EBITDA proxy','No organization-specific adjustments'),
    ('expense_per_case','total_expense / patient_volume','USD/case','Cost intensity','Positive volume required'),
    ('supply_expense_per_case','supply_expense / cases_supported','USD/case','Supply intensity','Count cases once across categories, positive only'),
    ('budget_expense','planned labor + planned other + budget_supply_expense','USD','Total expense plan','Supply already included'),
    ('budget_variance','actual - budget','USD','Positive expense gap unfavorable, positive revenue gap favorable','Compare identical periods and filters'),
]

def schema(c):
    c.execute('CREATE TABLE quality(check_name TEXT,status TEXT,detail TEXT)')
    c.execute('CREATE TABLE metric_definitions(metric_name TEXT PRIMARY KEY,formula TEXT,units TEXT,interpretation TEXT,data_caveats TEXT)')
    c.executemany('INSERT INTO metric_definitions VALUES(?,?,?,?,?)', DEFINITIONS)
    c.execute('CREATE TABLE budget_periods(period TEXT PRIMARY KEY NOT NULL)')
    c.executemany('INSERT INTO budget_periods VALUES(?)', [(m,) for m in MONTHS])
    cols = 'period TEXT NOT NULL REFERENCES budget_periods(period)'
    for table,(field,names) in DIM.items():
        c.execute(f'CREATE TABLE {table}({field} INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL)')
        c.executemany(f'INSERT INTO {table} VALUES(?,?)', enumerate(names,1))
        if field == 'supply_category_id':
            op = cols + ', patient_volume INTEGER NOT NULL CHECK(patient_volume>=0)'
            op += ''.join(f', {f} REAL NOT NULL CHECK({f}>=0)' for f in MONEY)
            c.execute(f'CREATE TABLE monthly_operations({op}, PRIMARY KEY({KEY}), CHECK(budget_expense>=budget_supply_expense))')
        cols += f', {field} INTEGER NOT NULL REFERENCES {table}({field})'
    c.execute(f'''CREATE TABLE supply_usage({cols},
        units_used INTEGER NOT NULL CHECK(units_used>=0), unit_cost REAL NOT NULL CHECK(unit_cost>=0),
        supply_expense REAL NOT NULL CHECK(abs(supply_expense-units_used*unit_cost)<0.005),
        cases_supported INTEGER NOT NULL CHECK(cases_supported>=0),
        PRIMARY KEY({KEY},supply_category_id), FOREIGN KEY({KEY}) REFERENCES monthly_operations({KEY}))''')
    c.execute(f'''CREATE VIEW facts AS SELECT o.*,s.supply_expense FROM monthly_operations o JOIN
        (SELECT {KEY}, round(sum(supply_expense),2) AS supply_expense FROM supply_usage GROUP BY {KEY}) s USING({KEY})''')
    c.execute(f'CREATE TABLE source_mapping({KEY},raw_code TEXT, resolved_id INTEGER)')

def populate(c):
    rng = Random(SEED)
    for i,m in enumerate(MONTHS):
        season = 1 + .092*sin((i+2)*pi/6) + i*.003
        for loc,size in enumerate([1.2, .94, .83],1):
            ramp = min(1, .4+i*.06) if loc==3 else 1
            for line,price in enumerate([2600,2100,1850,2400,1550],1):
                shift = (1.18 if line==2 else .85 if line==5 else 1) if 30<=i<=32 else 1
                for cc in range(1,9):
                    key = m,loc,line,cc
                    plan = (43+cc*3)*size*ramp*season
                    cases = round(plan*shift*rng.uniform(.93,1.07))
                    items, budget = [], 0
                    for cat,(rate,p) in enumerate(zip(USAGE,PRICE),1):
                        if cat==1:
                            rate *= [2.8,.5,.38,1.4,.12][line-1]
                        units = round(cases*rate*rng.uniform(.96,1.04))
                        budget += plan*rate*p
                        cost = round(p*(1.65 if cat==1 and i>=33 else 1),2)
                        items.append((*key,cat,units,cost,round(units*cost,2),cases))
                    labor = price*.49*(.6*plan+.4*cases)*rng.uniform(.96,1.04)
                    other = price*.19*cases*rng.uniform(.96,1.04)
                    values = (cases*price*.02,labor,other,cases*price*rng.uniform(.97,1.03),
                              price*plan,plan*price*.68+budget,budget)
                    c.execute('INSERT INTO monthly_operations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                              (*key,cases,*[round(v,2) for v in values]))
                    c.executemany('INSERT INTO supply_usage VALUES(?,?,?,?,?,?,?,?,?)',items)
                    raw = 'CC-X' if key==('2026-11',1,1,8) else f'CC-{cc}'
                    c.execute('INSERT INTO source_mapping VALUES(?,?,?,?,?,?)', (*key,raw,cc))

def validate(c):
    c.execute('DELETE FROM quality')
    def record(title,detail,status='PASS'):
        c.execute('INSERT INTO quality VALUES(?,?,?)',(title,status,detail))
    def require(ok, label):
        if not ok:
            raise ValueError(label)
    def scalar(sql):
        return c.execute(sql).fetchone()[0]
    require(scalar('PRAGMA integrity_check')=='ok','Invalid ranges or integrity')
    require(not c.execute('PRAGMA foreign_key_check').fetchall(),'Missing dimension mapping')
    for t,(field,names) in DIM.items():
        require(c.execute(f'SELECT * FROM {t} ORDER BY {field}').fetchall()==list(enumerate(names,1)),t)
        record(t.replace('_',' ').title(),f'{len(names)} unique IDs and names, all references valid')
    require([x[0] for x in c.execute('SELECT * FROM budget_periods ORDER BY period')]==MONTHS,'Budget periods')
    record('Budget periods','36 consecutive unique periods • Jan 2024 to Dec 2026')
    for t,n in [('monthly_operations',4320),('supply_usage',43200),('facts',4320)]:
        require(scalar(f'SELECT count(*) FROM {t}')==n,t)
        record(t,f'{n:,} rows at expected grain')
    require(not scalar(f'SELECT count(*) FROM supply_usage JOIN monthly_operations USING({KEY}) WHERE cases_supported!=patient_volume'),'Case mismatch')
    for col,src in [('supply_expense','supply_usage'),('net_revenue','monthly_operations'),('budget_expense','monthly_operations')]:
        delta=abs(scalar(f'SELECT sum({col}) FROM {src}')-scalar(f'SELECT sum({col}) FROM facts'))
        require(delta<=.01,col)
        record(col.replace('_',' ').title(),f'Absolute difference ${delta:.2f} • tolerance $0.01')
    issues=c.execute("SELECT * FROM source_mapping WHERE raw_code != 'CC-'||cost_center_id OR resolved_id!=cost_center_id").fetchall()
    require(issues==[('2026-11',1,1,8,'CC-X',8)],'Unexpected source mapping')
    record('Source cost center','Nov 2026 • North Campus / Surgery • CC-X unmapped. Retained using generator key 8 (Rehabilitation). Verify upstream code.','WARN')

def build(path=DB):
    path=Path(path)
    with TemporaryDirectory(dir=path.parent) as temp:
        new=Path(temp)/'new.db'
        c=sqlite3.connect(new)
        try:
            c.execute('PRAGMA foreign_keys=ON')
            with c:
                schema(c)
                populate(c)
                validate(c)
        finally:
            c.close()
        new.replace(path)

if __name__=='__main__':
    build()
    with sqlite3.connect(DB) as conn:
        for row in conn.execute('SELECT * FROM quality'):
            print(' | '.join(row))
