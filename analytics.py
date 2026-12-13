import datetime as dt
from collections import defaultdict
import pandas as pd
import streamlit as st


def day(value):
    return dt.date.fromisoformat(str(value)[:10])


def summarize(rows, key):
    groups=defaultdict(list)
    for r in rows: groups[r[key]].append(r)
    result=[]
    for name, items in sorted(groups.items()):
        profits=[r['Venta']-r['Costo']-r['Gastos venta'] for r in items]
        costs=[r['Costo']+r['Gastos venta'] for r in items]
        result.append({'Grupo':name,'Unidades':len(items),'Ingresos':sum(r['Venta'] for r in items),'Ganancia':sum(profits),'Ganancia promedio':round(sum(profits)/len(items)), 'Rentabilidad %':round(100*sum(profits)/sum(costs),2) if sum(costs) else None,'Días promedio':round(sum(r['Días'] for r in items)/len(items),1)})
    return result


def render(query,cash):
    st.subheader('Estadísticas e inteligencia comercial')
    today=dt.date.today()
    raw=query('SELECT s.sold_date,i.model,s.channel,s.price,s.cost,s.fees,i.purchase_date FROM sales s JOIN inventory i ON i.id=s.inventory_id')
    moves=query("SELECT day,amount FROM finance_movements WHERE kind='Gasto general'")
    neg=query('SELECT id,model,published,agreed,status,created FROM negotiations')
    inv=query('SELECT id,model,purchase_date,purchase_price+shipping_cost+repair_cost+other_cost,resale_price,status FROM inventory WHERE NOT EXISTS (SELECT 1 FROM sales WHERE inventory_id=inventory.id)')
    dates=[day(r[0]) for r in raw]+[day(r[0]) for r in moves]+[day(r[5]) for r in neg]
    start_default=min(dates+[today.replace(day=1)])
    a,b=st.columns(2); start=a.date_input('Desde',start_default,key='stats_start'); end=b.date_input('Hasta',today,key='stats_end')
    if start>end: st.error('La fecha inicial debe ser anterior o igual a la final.'); return
    rows=[{'Fecha':day(d),'Modelo':m,'Canal':c,'Venta':p,'Costo':cost,'Gastos venta':f,'Días':(day(d)-day(bought)).days} for d,m,c,p,cost,f,bought in raw if start<=day(d)<=end]
    revenue=sum(r['Venta'] for r in rows); cost=sum(r['Costo']+r['Gastos venta'] for r in rows); profit=revenue-cost; general=sum(a for d,a in moves if start<=day(d)<=end)
    a,b,c=st.columns(3); a.metric('Ingresos',cash(revenue)); b.metric('Ganancia de ventas',cash(profit)); c.metric('Resultado tras gastos generales',cash(profit-general))
    a,b,c=st.columns(3); a.metric('Equipos vendidos',len(rows)); b.metric('Rentabilidad sobre costo',f'{profit/cost:.1%}' if cost else 'Sin datos'); c.metric('Días promedio hasta venta',f"{sum(r['Días'] for r in rows)/len(rows):.1f}" if rows else 'Sin datos')
    st.caption('Ventas por fecha de cobro. Rentabilidad ponderada por costo, incluidos gastos de venta. Resultado no incluye pérdidas por devoluciones ni impuestos.')
    if rows:
        st.metric('Ganancia promedio por equipo',cash(round(profit/len(rows))))
        for label,key in [('Por modelo','Modelo'),('Por canal','Canal')]:
            st.markdown('### '+label); df=pd.DataFrame(summarize(rows,key)).sort_values('Ganancia',ascending=False); st.dataframe(df,hide_index=True); st.bar_chart(df.set_index('Grupo')['Ganancia']); st.download_button('Exportar '+label.lower(),df.to_csv(index=False).encode('utf-8-sig'),key+'.csv',key='stats_'+key)
    else: st.info('Sin ventas en el período seleccionado.')
    monthly=defaultdict(lambda:[0,0,0])
    for r in rows:
        k=r['Fecha'].strftime('%Y-%m'); monthly[k][0]+=r['Venta']; monthly[k][1]+=r['Venta']-r['Costo']-r['Gastos venta']
    for d,a in moves:
        if start<=day(d)<=end: monthly[day(d).strftime('%Y-%m')][2]+=a
    if monthly:
        df=pd.DataFrame([{'Mes':k,'Ingresos':v[0],'Ganancia ventas':v[1],'Gastos generales':v[2],'Resultado':v[1]-v[2]} for k,v in sorted(monthly.items())]); st.markdown('### Evolución mensual'); st.line_chart(df.set_index('Mes')[['Ingresos','Resultado']]); st.dataframe(df,hide_index=True); st.download_button('Exportar meses',df.to_csv(index=False).encode('utf-8-sig'),'meses.csv')
    st.markdown('### Negociaciones')
    cohort=[r for r in neg if start<=day(r[5])<=end]; purchased=[r for r in cohort if r[4] in ('Equipo comprado','Equipo vendido')]; discounts=[(r[2]-r[3])/r[2] for r in purchased if r[2]>0 and r[3] and r[3]>0]
    a,b,c=st.columns(3); a.metric('Oportunidades registradas',len(cohort)); b.metric('Conversión a compra',f'{len(purchased)/len(cohort):.1%}' if cohort else 'Sin datos'); c.metric('Descuento promedio acordado',f'{sum(discounts)/len(discounts):.1%}' if discounts else 'Sin datos')
    st.caption('Cohorte por fecha de creación y estado actual. No representa un embudo histórico: los cambios de estado anteriores no se guardan. Descuento sobre precio publicado de compras con precio acordado.')
    if cohort:
        df=pd.DataFrame([(r[1],r[4]) for r in cohort],columns=['Modelo','Estado']); counts=df.groupby(['Modelo','Estado']).size().reset_index(name='Cantidad'); st.dataframe(counts,hide_index=True); st.bar_chart(df['Estado'].value_counts()); st.download_button('Exportar negociaciones',counts.to_csv(index=False).encode('utf-8-sig'),'negociaciones_estadisticas.csv')
    st.markdown('### Antigüedad del inventario actual')
    st.caption('Inventario actual, independiente del filtro de fechas. Antigüedad desde compra, no desde recepción.')
    data=[{'Código':oid[:8],'Modelo':m,'Estado':status,'Días':(today-day(d)).days,'Inversión':c,'Reventa estimada':p} for oid,m,d,c,p,status in inv if status not in ('Vendido','Devuelto','Cancelado')]
    st.metric('Capital en inventario activo',cash(sum(r['Inversión'] for r in data)))
    if data:
        df=pd.DataFrame(data).sort_values('Días',ascending=False); st.dataframe(df,hide_index=True); st.download_button('Exportar antigüedad',df.to_csv(index=False).encode('utf-8-sig'),'antiguedad.csv')
    else: st.info('No hay inventario activo.')
