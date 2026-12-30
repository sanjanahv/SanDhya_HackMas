import server
s=server.get()
names={m['id']:m['site'] for m in s['photos']}
cases={37:'yellow JCB',39:'blue metal gate',51:'green and white apartments',53:'red scooter',75:'painted numbers',97:'exterior stairs',96:'black double gate',99:'unfinished apartments at sunset',100:'large tree casting a shadow'}
cases.update({int(m['site'][6:]):q for m in s['photos'] for term,q in [('Twin high','twin towers'),('Single tall','pine tree'),('flags','orange flags'),('Three rooftop','rooftop water tanks'),('Black water tank beside','black water tank and blue house')] if term in m.get('landmark','')})
for m in s['photos']:
 if m['site'] in ['PHOTO-'+str(i) for i in cases]: print(m['site'],m.get('landmark'))
for i,term in cases.items():
 q='show me the plot with '+term
 a=server.ask({'q':q})
 print(term,[names[x['id']] for x in server.rank_photos(q,use_notes=False)[:3]],'hybrid',[names[x['id']] for x in a.get('photos',[])[:3]],flush=True)
print(server.ask({'q':'which client is linked to photo 100'})['text'])
