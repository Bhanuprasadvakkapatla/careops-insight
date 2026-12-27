from streamlit.testing.v1 import AppTest

def test_flow():
    app=AppTest.from_file('app.py',default_timeout=20).run()
    assert not app.exception
    app.sidebar.selectbox[2].select('North Campus').run()
    assert len(app.metric)==6
    for page in app.radio[0].options[1:]:
        app.radio[0].set_value(page).run()
        assert not app.exception
    assert not app.get('download_button')
    app.checkbox[0].check().run()
    assert app.get('download_button')
    app.sidebar.selectbox[2].select('All').run()
    assert not app.get('download_button')

def test_filtered_totals():
    import sqlite3
    from queries import select
    from analytics import metrics
    db=sqlite3.connect('data.db')
    db.row_factory=sqlite3.Row
    key=db.execute("select location_id from locations where name='North Campus'").fetchone()[0]
    actual=metrics([r for r in select(db,{'location_id':key},'2026-12') if r['period']>='2026-10'])
    spend=db.execute("select sum(supply_expense) from supply_usage where location_id=? and period>='2026-10'",(key,)).fetchone()[0]
    base=db.execute("select sum(labor_expense+other_operating_expense) from monthly_operations where location_id=? and period>='2026-10'",(key,)).fetchone()[0]
    assert abs(actual['total_expense']-base-spend)<.01
    app=AppTest.from_file('app.py',default_timeout=20).run()
    app.sidebar.selectbox[2].select('North Campus').run()
    assert next(x.value for x in app.metric if x.label=='Operating expense')==f'${base+spend:,.0f}'
