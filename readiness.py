import json

def enable(q,oid,payload=None):
    from publications import risks
    from inspection import CHECKS
    rows=q('SELECT status FROM inventory WHERE id=?',(oid,))
    if not rows or rows[0][0] not in ('Recibido','En revisión técnica','Disponible para venta','En reparación o mantenimiento'): return ['Estado no habilitable']
    if payload is None:
        ins=q('SELECT payload FROM inspections WHERE inventory_id=? ORDER BY created DESC LIMIT 1',(oid,)); payload=json.loads(ins[0][0]) if ins else {}
    hist=q('SELECT imei,source,result FROM imei_checks WHERE inventory_id=? ORDER BY checked DESC',(oid,))
    prot=q('SELECT state FROM protection WHERE inventory_id=?',(oid,))
    issues=risks('Disponible para venta',payload,hist,prot[0][0] if prot else '')
    checks=payload.get('checks',{})
    if payload.get('decision')!='Evaluar venta': issues.append('Decisión de inspección pendiente')
    if not isinstance(payload.get('battery'),int) or payload['battery']<75: issues.append('Batería requiere evaluación detallada')
    for group in ('Funcionamiento','Componentes','Estado físico'):
        if any(checks.get(k) not in ('Correcto','No aplica') for k in CHECKS[group]): issues.append(group+': excepciones o pendientes requieren evaluación detallada')
    if q('SELECT id FROM sales WHERE inventory_id=?',(oid,)): issues.append('Venta registrada')
    if not issues:
        q("UPDATE inventory SET status='Disponible para venta',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('Recibido','En revisión técnica','Disponible para venta','En reparación o mantenimiento') AND NOT EXISTS (SELECT 1 FROM sales WHERE inventory_id=?) AND NOT EXISTS (SELECT 1 FROM protection WHERE inventory_id=? AND state IN ('Solicitada','Aprobada','Enviada','Reembolso pendiente'))",(oid,oid,oid))
        if q('SELECT status FROM inventory WHERE id=?',(oid,))[0][0]!='Disponible para venta': issues.append('El estado cambió; vuelve a revisar')
    return issues
