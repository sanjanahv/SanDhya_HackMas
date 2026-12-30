import io,json,datetime as dt
from fastapi import APIRouter,HTTPException,Response
from business_metrics import report
import store
from report_trends import enrich,FEATURES
from business_history import historical
from app_clock import local_now
from pydantic import BaseModel,Field,ConfigDict
router=APIRouter()
with store.lock,store.db:
    store.db.execute('CREATE TABLE IF NOT EXISTS inventory_reviews(id TEXT PRIMARY KEY,revision INTEGER,payload TEXT)')
    store.db.execute('CREATE TABLE IF NOT EXISTS demand_counts(day TEXT,location TEXT,tags TEXT,n INTEGER,PRIMARY KEY(day,location,tags))')

class InventoryReview(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str
    revision:int=Field(ge=0)
    listed:dt.date|None=None
    reviewed:bool
    features:list[str]

@router.post('/api/analytics/inventory-review')
def review_inventory(body:InventoryReview):
    if (body.listed and body.listed>local_now().date()) or set(body.features)-set(FEATURES) or len(body.features)!=len(set(body.features)) or (body.features and not body.reviewed):
        raise HTTPException(422,'Check the listing date and feature selection')
    with store.lock,store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if not any(t['id']==body.id for t in store.state()['sites']):raise HTTPException(404,'Unknown property')
        old=store.db.execute('SELECT revision FROM inventory_reviews WHERE id=?',(body.id,)).fetchone()
        if (old[0] if old else 0)!=body.revision:raise HTTPException(409,'Review changed. Reload before editing.')
        store.db.execute('INSERT OR REPLACE INTO inventory_reviews VALUES(?,?,?)',(body.id,body.revision+1,body.model_dump_json()))
    return dict(saved=True)

class RequestCount(BaseModel):
    model_config=ConfigDict(extra='forbid')
    location:str
    tags:list[str]=Field(min_length=1,max_length=6)

@router.post('/api/analytics/request')
def record_request(body:RequestCount):
    with store.lock,store.db:
        if body.location not in {s['name'] for s in store.state()['sites']} or set(body.tags)-set(FEATURES) or len(body.tags)!=len(set(body.tags)):
            raise HTTPException(422,'Select a recorded location and distinct features')
        store.db.execute('INSERT INTO demand_counts VALUES(?,?,?,1) ON CONFLICT(day,location,tags) DO UPDATE SET n=n+1',(local_now().date().isoformat(),body.location,json.dumps(sorted(body.tags))))
    return dict(saved=True)


@router.get('/api/analytics')
def dashboard(start:dt.date|None=None,end:dt.date|None=None,location:str='',status:str='',stage:str='',outcome:str='',export:str=''):
    from server import get
    if start and end and start>end:raise HTTPException(422,'Check date order')
    with store.lock:
        s=get()
        history=[(k,i,json.loads(a or '{}') or {},json.loads(b or '{}') or {},at) for k,i,a,b,at in store.db.execute("SELECT kind,record_id,before_json,after_json,at FROM activity WHERE kind IN ('sites','meetings')")]
        facts={i:dict(json.loads(data),revision=rev) for i,rev,data in store.db.execute('SELECT id,revision,payload FROM inventory_reviews')}
        requests=[(dt.date.fromisoformat(day),place,json.loads(tags),n) for day,place,tags,n in store.db.execute('SELECT * FROM demand_counts ORDER BY day')]
    r=enrich(report(s,history,start,end,location,status,stage,outcome),s,history,requests,start,end,location,status,stage,outcome)
    historical(r,{t['id']:t for t in s['sites']},history,facts,local_now().date(),start,end)
    r['reviews']={t['id']:facts[t['id']] for t in r['inventory'] if t['id'] in facts}
    if not export:return r
    buf=io.BytesIO()
    lines=['FlowFiles Real Estate',str(dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))),' | '.join(f'{k}: {x or "All"}' for k,x in zip(('Start','End','Location','Property','Client stage','Outcome'),(start,end,location,status,stage,outcome))),r['summary'],r['coverage']]
    lines.extend(f'{k}: {v if v is not None else "Unavailable"}' for k,v in r['metrics'].items())
    if r['comparison']:
        lines.append('Previous period '+r['previous'])
        for key,v in r['comparison'].items():lines.append(f"{key}: {v['current']} vs {v['previous']} (change {v['delta']:+})")
    charts={**r['charts'],**r['requests'],'Inventory changes':r['inventoryChanges']}
    if export=='xlsx':
        from openpyxl import Workbook
        book=Workbook();book.active.title='Summary'
        def append(sheet,row):
            sheet.append(list(row))
            for cell in sheet[sheet.max_row]:
                if cell.data_type=='f':cell.data_type='s'
        for line in lines:append(book.active,[line])
        totals=book.create_sheet('Distributions')
        append(totals,['Metric','Category','Count'])
        for key,counts in charts.items():
            for label,value in counts.items():append(totals,[key,label,value])
        for key in ('inventory','clients','meetings','sales','demand','conversion','supply'):
            sheet=book.create_sheet(key);sheet.freeze_panes='A2'
            if r[key]:append(sheet,r[key][0].keys())
            for record in r[key]:append(sheet,record.values())
            sheet.auto_filter.ref=sheet.dimensions
        from openpyxl.styles import PatternFill,Font,Alignment
        from openpyxl.utils import get_column_letter
        for sheet in book:
            for cell in sheet[1]:
                cell.font=Font(bold=True,color='FFFFFF')
                cell.fill=PatternFill('solid',fgColor='10354A')
            for idx,col in enumerate(sheet.columns,1):
                sheet.column_dimensions[get_column_letter(idx)].width=min(80,max(15,max(len(str(c.value)) for c in col)+3))
            if sheet==book.active:
                for row in sheet:
                    row[0].alignment=Alignment(wrap_text=True)
                    sheet.row_dimensions[row[0].row].height=18*(1+len(str(row[0].value))//68)
        book.save(buf);mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    elif export=='pdf':
        from reportlab.pdfgen.canvas import Canvas
        import textwrap
        pdf=Canvas(buf)
        def heading():
            pdf.setFillColor('#10354a');pdf.rect(0,792,600,50,fill=1,stroke=0)
            pdf.setFillColor('white');pdf.drawString(40,810,'FlowFiles   /   Business report')
            pdf.drawRightString(550,810,str(pdf.getPageNumber()))
            return 760
        y=heading()
        for label,counts in charts.items():
            lines.extend(f'{label} | {k}: {v}' for k,v in counts.items())
        for row in r['conversion']:lines.append(f"Conversion {row['month']}: {row['confirmed']}/{row['clients']} ({row['percent']}%)")
        for row in r['supply']:
            forecast=row['projected'] if row['projected'] is not None else 'insufficient data'
            lines.append(f"{row['location']} / {row['feature']}: {row['requests']} requests, {row['gap']}, projected: {forecast}")
        for line in lines:
            for chunk in textwrap.wrap(line,76):
                if y<52:pdf.showPage();y=heading()
                pdf.setFillColor('#10354a');pdf.drawString(40,y,chunk);y-=19
        pdf.save();mime='application/pdf'
    else:raise HTTPException(422,'Unsupported format')
    return Response(buf.getvalue(),media_type=mime,headers={'Content-Disposition':f'attachment; filename="FlowFiles.{export}"','Cache-Control':'no-store'})
