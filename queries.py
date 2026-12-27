from collections import defaultdict
from analytics import metrics

def group(rows,key,names=None):
    buckets=defaultdict(list)
    for row in rows:
        value=row[key]
        buckets[names[value] if names else value].append(row)
    return {label:metrics(items) for label,items in sorted(buckets.items())}

def select(db,filters,end,supply=False):
    clauses=['period<=?']
    args=[end]
    for field in ('location_id','service_line_id','cost_center_id'):
        if filters.get(field) is not None:
            clauses.append(field+'=?')
            args.append(filters[field])
    table='supply_usage' if supply else 'facts'
    return [dict(row) for row in db.execute('SELECT * FROM '+table+' WHERE '+' AND '.join(clauses)+' ORDER BY period',args)]
