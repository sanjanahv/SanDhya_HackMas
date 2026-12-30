import io,json,datetime as dt
from fastapi import APIRouter,HTTPException,Response
from business_metrics import report
import store
router=APIRouter()

@router.get('/api/analytics')
def dashboard(start:dt.date|None=None,end:dt.date|None=None,location:str='',status:str='',stage:str='',outcome:str='',export:str=''):
    from server import get
    if start and end and start>end:raise HTTPException(422,'Check date order')
    with store.lock:
        s=get()
        history=[(k,i,json.loads(a or '{}') or {},json.loads(b or '{}') or {},at) for k,i,a,b,at in store.db.execute("SELECT kind,record_id,before_json,after_json,at FROM activity WHERE kind IN ('sites','meetings')")]
    r=report(s,history,start,end,location,status,stage,outcome)
    if not export:return r
    buf=io.BytesIO()
    lines=['FlowFiles Real Estate',str(dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))),' | '.join(str(x or 'All') for x in (start,end,location,status,stage,outcome)),r['summary'],r['coverage']]
    lines.extend(f'{k}: {v if v is not None else "Unavailable"}' for k,v in r['metrics'].items())
    if export=='xlsx':
        from openpyxl import Workbook
        book=Workbook();book.active.title='Summary'
        def append(sheet,row):
            sheet.append(list(row))
            for cell in sheet[sheet.max_row]:
                if cell.data_type=='f':cell.data_type='s'
        for line in lines:append(book.active,[line])
        for key in ('inventory','clients','meetings','sales'):
            sheet=book.create_sheet(key);sheet.freeze_panes='A2'
            if r[key]:append(sheet,r[key][0].keys())
            for record in r[key]:append(sheet,record.values())
            sheet.auto_filter.ref=sheet.dimensions
        book.save(buf);mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    elif export=='pdf':
        from reportlab.pdfgen.canvas import Canvas
        import textwrap
        pdf=Canvas(buf);y=790
        for label,counts in r['charts'].items():
            lines.extend(f'{label} | {k}: {v}' for k,v in counts.items())
        for line in lines:
            for chunk in textwrap.wrap(line,76):
                if y<52:pdf.showPage();y=790
                pdf.setFillColor('#10354a');pdf.drawString(40,y,chunk);y-=19
        pdf.save();mime='application/pdf'
    else:raise HTTPException(422,'Unsupported format')
    return Response(buf.getvalue(),media_type=mime,headers={'Content-Disposition':f'attachment; filename="FlowFiles.{export}"','Cache-Control':'no-store'})

