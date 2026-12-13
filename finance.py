import datetime, uuid
import streamlit as st
import storage

def register_sale(url, oid, day, channel, payment, price, fees, notes):
    if price<=0 or fees<0: raise ValueError('Importes inválidos')
    with storage.connect(url) as db:
        def q(sql,args=()): return storage.run(db,sql,args,bool(url))
        rows=q('SELECT purchase_price,shipping_cost,repair_cost,other_cost,status,purchase_date FROM inventory WHERE id=?'+(' FOR UPDATE' if url else ''),(oid,))
        if not rows or rows[0][4] in ('Devuelto','Cancelado'): raise ValueError('Equipo no disponible')
        if q("SELECT 1 FROM protection WHERE inventory_id=? AND state IN ('Solicitada','Aprobada','Enviada','Reembolso pendiente','Cerrada')",(oid,)): raise ValueError('Devolución activa o cerrada')
        if str(day)<str(rows[0][5]): raise ValueError('Fecha anterior a compra')
        q('INSERT INTO sales(id,inventory_id,sold_date,channel,payment,price,fees,cost,notes) VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,oid,str(day),channel,payment,price,fees,sum(rows[0][:4]),notes))
        q("UPDATE inventory SET status='Vendido',updated_at=CURRENT_TIMESTAMP WHERE id=?",(oid,))

def sales(query,url,cash,equipment_id=None):
    st.subheader('Ventas de iPhone')
    rows=query("SELECT id,model,purchase_price+shipping_cost+repair_cost+other_cost FROM inventory WHERE status NOT IN ('Devuelto','Cancelado') AND NOT EXISTS (SELECT 1 FROM sales WHERE inventory_id=inventory.id)")
    if equipment_id is not None: rows=[r for r in rows if r[0]==equipment_id]
    if rows:
        r=rows[0] if equipment_id is not None else st.selectbox('Equipo',rows,format_func=lambda r:f'{r[1]} · {r[0][:8]} · {cash(r[2])}')
        with st.form('sale'+r[0]):
            day=st.date_input('Fecha de venta'); channel=st.selectbox('Canal',['Facebook Marketplace','WhatsApp','Otro']); payment=st.selectbox('Pago',['Efectivo','Transferencia','Nequi','Daviplata','Mixto','Otro']); price=st.number_input('Precio cobrado',min_value=1,value=r[2],step=10000); fees=st.number_input('Gastos de venta',min_value=0,step=1000); notes=st.text_area('Observaciones'); confirm=st.checkbox('Confirmo que recibí el pago')
            if st.form_submit_button('Registrar venta'):
                if not confirm: st.error('Confirma el cobro.')
                else:
                    try: register_sale(url,r[0],day,channel,payment,price,fees,notes)
                    except Exception: st.error('No se pudo registrar la venta. Revisa fecha, datos o duplicados.')
                    else: st.rerun()
    else: st.info('No hay equipos pendientes de registrar como venta.')
    import pandas as pd
    data=query('SELECT s.sold_date,i.model,s.channel,s.payment,s.price,s.cost,s.fees,s.price-s.cost-s.fees FROM sales s JOIN inventory i ON i.id=s.inventory_id ORDER BY s.sold_date DESC')
    if equipment_id is not None:
        data=query('SELECT s.sold_date,i.model,s.channel,s.payment,s.price,s.cost,s.fees,s.price-s.cost-s.fees FROM sales s JOIN inventory i ON i.id=s.inventory_id WHERE s.inventory_id=?',(equipment_id,))
    df=pd.DataFrame(data,columns=['Fecha','Modelo','Canal','Pago','Venta','Costo','Gastos venta','Ganancia']); st.dataframe(df); st.download_button('Exportar ventas',df.to_csv(index=False),'ventas.csv')

def finances(query,cash):
    st.subheader('Finanzas · COP')
    st.caption('Registra reembolsos de Protect únicamente en Devoluciones, no nuevamente aquí.')
    initial=int(dict(query('SELECT key,value FROM settings')).get('capital_initial','0'))
    with st.form('capital'):
        value=st.number_input('Capital inicial',min_value=0,value=initial,step=100000)
        if st.form_submit_button('Guardar capital inicial'):
            query("INSERT OR REPLACE INTO settings VALUES('capital_initial',?)",(str(value),)); st.rerun()
    moves=query('SELECT day,kind,amount,notes FROM finance_movements ORDER BY day DESC')
    sums={k:sum(r[2] for r in moves if r[1]==k) for k in ['Aporte','Retiro','Gasto general','Reembolso compra']}
    sales_rows=query('SELECT inventory_id,price,fees,cost FROM sales'); sold={r[0] for r in sales_rows}
    inv=query('SELECT id,purchase_price+shipping_cost+repair_cost+other_cost,status FROM inventory')
    unsold=sum(r[1] for r in inv if r[0] not in sold and r[2] not in ('Devuelto','Cancelado'))
    all_cost=sum(r[1] for r in inv if r[0] not in sold)+sum(r[3] for r in sales_rows)
    revenue=sum(r[1] for r in sales_rows); fees=sum(r[2] for r in sales_rows); profit=revenue-fees-sum(r[3] for r in sales_rows)-sums['Gasto general']
    available=initial+sums['Aporte']-sums['Retiro']-sums['Gasto general']+sums['Reembolso compra']-all_cost+revenue-fees
    a,b,c=st.columns(3); a.metric('Disponible estimado',cash(available)); b.metric('Inventario activo',cash(unsold)); c.metric('Ganancia de ventas menos gastos generales',cash(profit)); st.metric('Ingresos por ventas',cash(revenue)); st.metric('Equipos vendidos',len(sales_rows))
    st.caption('Caja estimada: supone compras y gastos pagados, ventas cobradas. Incluye compras devueltas hasta registrar su reembolso. No registra cuentas por cobrar ni deudas. Capital inicial debe corresponder al inicio del historial registrado.')
    if available<0: st.warning('Saldo negativo: revisa capital inicial, aportes y compras registradas.')
    with st.form('movement'):
        day=st.date_input('Fecha'); kind=st.selectbox('Movimiento',list(sums)); amount=st.number_input('Monto',min_value=1,step=10000); notes=st.text_area('Concepto');
        if st.form_submit_button('Registrar movimiento'):
            if not notes.strip(): st.error('Indica el concepto.')
            else: query('INSERT INTO finance_movements VALUES(?,?,?,?,?)',(uuid.uuid4().hex,str(day),kind,amount,notes)); st.rerun()
    import pandas as pd
    df=pd.DataFrame(moves,columns=['Fecha','Tipo','Monto','Concepto']); st.dataframe(df); st.download_button('Exportar movimientos',df.to_csv(index=False),'movimientos.csv')
