"""Run read-only on the machine that owns the OpenCode history."""
import json, sqlite3, os, pathlib, sys, time, re
def catalog(query):
    db=pathlib.Path.home()/'.local/share/opencode/opencode.db'
    if not query.get('id'):
        try:db.stat()
        except FileNotFoundError:
            # OpenCode creates its store on first use. A new worker has no chats yet.
            return {'rows':[]}
    conn=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=3)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    tables={x[0] for x in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    result=[]
    for gen,table in [('1','session'),('2','session_v2')]:
        if table not in tables:continue
        if query.get('id'):
            if gen!=query['gen']:continue
            row=conn.execute(f"select directory from {table} where id=?",(query['id'],)).fetchone()
            if not row:raise LookupError('Session missing')
            return {'items':preview(conn,query['id'],gen)}
        for row in conn.execute(f"""SELECT id, title, directory, version, time_updated updated,time_archived archived
                    FROM {table} WHERE parent_id is null ORDER BY time_updated DESC"""):
            r=dict(row)
            if not re.fullmatch('ses_[a-zA-Z0-9_-]+',r['id']):continue
            dr=r['directory'] or ''
            r['title']=str(r['title'] or 'Untitled chat')[:240]
            r['project']=pathlib.Path(dr).name or dr
            r['gen']=gen
            r['temporary']=bool(re.search(r'/(?:private/)?(?:tmp|var/folders)/|/AppData/Local/Temp/',dr.replace(chr(92),'/'),re.I))
            r['exists']=bool(dr) and not dr.startswith(('//',chr(92)*2)) and os.path.isdir(dr)
            result.append(r)
    return {'rows':sorted(result,key=lambda r:r['updated'],reverse=True)}

def preview(db,sid,gen):
    if gen=='1':
        sql="""select json_extract(m.data,'$.role') role,m.time_created ts,json_extract(p.data,'$.text') body
        from message m join part p on p.message_id=m.id and p.session_id=m.session_id
        where m.session_id=? and json_extract(p.data,'$.type')='text'
        and coalesce(json_extract(p.data,'$.synthetic'),0)=0 and coalesce(json_extract(p.data,'$.ignored'),0)=0
        and json_extract(m.data,'$.role') in ('user','assistant')
        order by m.time_created desc,m.id desc,p.id desc limit 32"""
    else:
        sql="""select m.type role,m.time_created ts,case when m.type='user' then json_extract(m.data,'$.text')
        else json_extract(p.data,'$.text') end body from session_message m
        left join session_part p on p.message_id=m.id and p.session_id=m.session_id and p.type='text'
        where m.session_id=? and m.type in ('user','assistant') and (m.type='user' or p.type='text')
        order by m.seq desc,p.ordinal desc limit 32"""
    out=[]
    for r in db.execute(sql,(sid,)):
        text=(r['body'] or '').strip()
        if not text:continue
        out.append({'role':r['role'],'time':r['ts'],'text':text[:6000]+('…' if len(text)>6000 else '')})
    return out[::-1]

if __name__=='__main__':
    print(json.dumps(catalog(json.loads(sys.argv[1]) if len(sys.argv)>1 else {}),ensure_ascii=True))
