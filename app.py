from pathlib import Path
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
from analytics import metrics, flags, forecast
from queries import group,select
from analyst import answer,brief,QUESTIONS

st.set_page_config(page_title="CareOps Insight",layout="wide",page_icon="◈")
st.markdown("""<style>
.block-container{padding-top:3.6rem;max-width:1550px}
h1{letter-spacing:-1.3px;font-size:2.15rem!important}
[data-testid=stMetric]{border:1px solid #d9e5e6;padding:14px;border-radius:12px;background:linear-gradient(130deg,#f4faf9,white)}
[data-testid=stMetricValue]{font-size:1.65rem;color:#075e59}
</style>""",unsafe_allow_html=True)
try:
    db=sqlite3.connect(Path(__file__).resolve().with_name('data.db').as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    dims={k:dict(db.execute(f'SELECT {k}_id,name FROM {t} ORDER BY name')) for k,t in zip(('location','service_line','cost_center','supply_category'),('locations','service_lines','cost_centers','supply_categories'))}
    months=[r[0] for r in db.execute('SELECT DISTINCT period FROM facts ORDER BY period')]
    if not months: raise ValueError()
except (sqlite3.Error,ValueError) as exc:
    st.text(str(exc))
    st.error('Warehouse unavailable. Run python generate.py and reload.')
    st.stop()
pages=['Executive overview','Service lines','Supply & quality','Forecast & scenarios','Analyst & brief']
filters={}
with st.sidebar:
    st.markdown('### ◈  CareOps Insight')
    st.caption('OPERATIONS  /  SYNTHETIC DEMO')
    page=st.radio('Workspace',pages,label_visibility='collapsed')
    st.divider()
    end=st.selectbox('Through month',months[::-1])
    window=st.selectbox('Reporting window',[3,1,6,12,36],format_func=lambda x:f'{x} months' if x!=1 else '1 month')
    start=months[max(0,months.index(end)-window+1)]
    context={'period':f'{start} to {end}'}
    for k in ('location','service_line','cost_center'):
        names=dims[k]
        pick=st.selectbox(k.replace('_',' ').title(),['All',*names.values()])
        context[k]=pick
        filters[k+'_id']=next((id for id,n in names.items() if n==pick),None)
    st.caption('Simulated operations only · USD')
st.caption('  ·  '.join(context.values()))
st.title(page)
history=select(db,filters,end)
rows=[r for r in history if r['period']>=start]
if not rows:
    st.info('No records match. Widen the filters.')
    st.stop()
m=metrics(rows)
groups=group(rows,'service_line_id',dims['service_line'])
monthly=pd.DataFrame.from_dict(group(rows,'period'),orient='index').rename_axis('Month').reset_index()
def chart(frame,x,y,title,color=None,bars=False):
    fig=(px.bar if bars else px.line)(frame,x=x,y=y,color=color,color_discrete_sequence=['#007e76','#e08846','#4263a6','#9f5386','#84a43b'],**({'barmode':'group'} if bars else {'markers':True}))
    fig.update_layout(height=300,margin=dict(t=12,l=0,r=5,b=0),legend=dict(orientation='h',title='',y=-.24),xaxis_title='',yaxis_title='',hovermode='x unified')
    fig.update_yaxes(gridcolor='#e5eeee')
    st.markdown('**'+title+'**')
    st.plotly_chart(fig,use_container_width=True,theme=None)
def table(data):
    st.dataframe(pd.DataFrame(data),hide_index=True,width='stretch')
def definitions():
    with st.expander('Metric formulas & limitations'):
        table([dict(r) for r in db.execute('SELECT * FROM metric_definitions')])
if page in pages[:2]:
    st.caption('Actual less budget  ·  Positive expense variance is unfavorable. Positive revenue variance is favorable. Rates use budget. EBITDA proxy equals contribution margin here.')
    if page==pages[0]:
        for col,(label,k) in zip(st.columns(3)*2,[('Patient volume','patient_volume'),('Net revenue','net_revenue'),('Operating expense','total_expense'),('EBITDA proxy','ebitda_proxy'),('Contribution margin','contribution_margin'),('Expense variance','expense_variance')]):
            v=m[k]
            col.metric(label,f'{v:,.0f}' if k=='patient_volume' else f'${v:,.0f}')
        a,b=st.columns(2)
        with a: chart(monthly.rename(columns={'total_expense':'Actual','budget_expense':'Budget'}),'Month',['Actual','Budget'],'Operating expense · USD',bars=True)
        with b: chart(monthly.rename(columns={'net_revenue':'Revenue','total_expense':'Expense'}),'Month',['Revenue','Expense'],'Revenue and expense · USD')
        ranking=sorted(groups.items(),key=lambda p:p[1]['expense_variance'])
        for col,label,seq,sign in zip(st.columns(2),['Largest overspend','Largest underspend'],[ranking[::-1],ranking],[1,-1]):
            hits=[(n,g['expense_variance']) for n,g in seq if sign*g['expense_variance']>0]
            col.write(label+'  ·  '+(f'{hits[0][0]}  {hits[0][1]:+,.2f} USD' if hits else 'None'))
        table([dict(Service=n,**{k:g[k] for k in ['net_revenue','total_expense','budget_expense','expense_variance','revenue_variance']}) for n,g in ranking[::-1]])
    else:
        detail=pd.DataFrame([dict(Service=n,Month=p,**v) for p in monthly.Month for n,v in group([r for r in rows if r['period']==p],'service_line_id',dims['service_line']).items()])
        chart(detail,'Month','expense_variance','Expense vs budget by service · USD','Service',True)
        table(detail)
        st.download_button('Download monthly detail',detail.to_csv(index=False),'services.csv','text/csv')
    definitions()
elif page==pages[2]:
    with st.expander('Warehouse checks · all periods and locations',expanded=True):
        checks=[dict(r) for r in db.execute('SELECT * FROM quality ORDER BY status DESC')]
        for c in checks:
            if c['status']!='PASS': st.warning(c['detail'])
        table(checks)
    cats=dims['supply_category']
    category=st.selectbox('Supply category',list(cats.values()),index=next((i for i,n in enumerate(cats.values()) if 'kit' in n.lower()),0))
    supplies=[r for r in select(db,filters,end,True) if cats[r['supply_category_id']]==category]
    df=pd.DataFrame([r for r in supplies if r['period']>=start])
    if df.empty: st.info('No category records.'); st.stop()
    trend=df.groupby(['period','location_id'],as_index=False)[['supply_expense','cases_supported']].sum()
    trend['Location']=trend.location_id.map(dims['location'])
    trend['USD per case']=trend.supply_expense/trend.cases_supported.where(trend.cases_supported>0)
    chart(trend,'period','USD per case',category+' · cost per supported case','Location')
    left,right=st.columns(2)
    with left: chart(trend,'period','supply_expense','Supply spend · USD','Location')
    with right: chart(trend,'period','cases_supported','Cases supported','Location')
    table(trend.drop(columns='location_id'))
    st.subheader('Exceptions across selected locations')
    st.caption('Pooled rate more than 10% above the preceding three months. History can precede the reporting window.')
    hits=[f for f in flags(supplies) if f['period']>=start]
    if hits: table(hits)
    else: st.info('No flags with sufficient comparison history.')
elif page==pages[3]:
    st.caption('Assumptions only · Volume scales revenue, recovery and supplies. Overhead changes independently. Facility ramp adds 5% volume each month up to 15%.')
    a,b,c,d=st.columns(4)
    try:
        f=forecast(history,a.slider('Volume change %',-25,25,5),b.slider('Supply cost / case %',-25,25,0),c.slider('Labor & overhead %',-25,25,0),d.slider('Ramp month · 0 off',0,6,0))
    except ValueError as e:
        st.info(str(e)+' Choose a later end month.'); st.stop()
    out=pd.concat([pd.DataFrame(f[k]).assign(Plan=k.title()) for k in ['baseline','scenario']])
    measure=st.selectbox('Compare',list(out.columns)[1:-1])
    chart(out,'period',measure,'Six-month outlook · scaled seasonal model','Plan')
    table(out.sort_values('period'))
    st.subheader('Forecast accuracy')
    st.caption(f"History {f['history_start']} to {end} · Held out {f['holdout_start']} to {end}. MAE in cases or USD. WAPE is a fraction. Blank means unavailable.")
    table(f['backtest'])
else:
    import hashlib
    st.caption('Local templates · No external model · Answers use the selected reporting window.')
    q=st.selectbox('Suggested questions',QUESTIONS)
    question=st.text_input('Or ask a question',placeholder='Which service line handled the most cases?')
    result=answer(question.strip() or q,context,groups)
    st.text(result['text'])
    with st.expander('Evidence and calculation',expanded=True):
        st.write(context)
        st.text(result['notes'])
        if result['evidence']: table(result['evidence'])
    st.divider()
    try: projection=forecast(history)['baseline']
    except ValueError: projection=[]
    draft=brief(context,groups,projection)
    st.markdown(draft.replace('$',r'\$'))
    if st.checkbox('I reviewed the figures, assumptions and limitations',key=hashlib.sha256(draft.encode()).hexdigest()):
        st.download_button('Export reviewed brief',brief(context,groups,projection,reviewed=True),'leadership.md','text/markdown')
db.close()
