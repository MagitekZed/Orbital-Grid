# Merge CelesTrak GP element sets + SATCAT into one compact data.json (one record per line).
import csv,sys,glob,os,json,datetime,collections
D,OUT=sys.argv[1],sys.argv[2]
gp={}
for f in sorted(glob.glob(D+'/gp/*.csv')):
    try:
        for r in csv.DictReader(open(f)): gp[r['NORAD_CAT_ID']]=r
    except Exception as e: print('bad',f,e)
sat={r['NORAD_CAT_ID']:r for r in csv.DictReader(open(D+'/satcat.csv'))}
def members(*gs):
    s=set()
    for g in gs:
        p=f'{D}/gp/grp_{g}.csv'
        if os.path.exists(p): s|={r['NORAD_CAT_ID'] for r in csv.DictReader(open(p))}
        else: print('missing group',g)
    return s
GROUPS=[('Starlink',members('starlink')),('OneWeb',members('oneweb')),('Amazon Kuiper',members('kuiper')),
 ('Qianfan & Guowang',members('qianfan','hulianwang')),('Navigation',members('gnss','gps-ops','glo-ops','galileo','beidou','sbas')),
 ('Space stations',members('stations')),('Military',members('military')),
 ('Earth observation',members('weather','resource','sar','planet','spire','dmc','argos')),
 ('Science & tech',members('science','geodetic','engineering','education','cubesat','amateur','satnogs','radar')),
 ('Communications',members('iridium-NEXT','globalstar','orbcomm','intelsat','ses','eutelsat','telesat','other-comm','x-comm','geo','tdrss','sarsat'))]
NAMES=[g[0] for g in GROUPS]+['Other active payloads','Inactive payloads','Rocket bodies','Fengyun-1C debris','Iridium-Cosmos debris','Other debris','Unidentified']
TYPES={'PAY':0,'R/B':1,'DEB':2,'UNK':3}
def ts(s): return datetime.datetime.fromisoformat(s).replace(tzinfo=datetime.timezone.utc).timestamp()
rows=[];cnt=collections.Counter()
for k,g in gp.items():
    s=sat.get(k,{})
    t=TYPES.get(s.get('OBJECT_TYPE','UNK'),3)
    if not s:
        n=g['OBJECT_NAME']; t=2 if ' DEB' in n else 1 if 'R/B' in n else 3
    ops=s.get('OPS_STATUS_CODE','')
    intl=g['OBJECT_ID'] or s.get('OBJECT_ID','')
    if t==0:
        gi=next((i for i,(nm,m) in enumerate(GROUPS) if k in m),None)
        if gi is None: gi=NAMES.index('Other active payloads' if ops in '+PBSX' and ops else 'Inactive payloads')
    elif t==1: gi=NAMES.index('Rocket bodies')
    elif t==2:
        gi=NAMES.index('Fengyun-1C debris' if intl.startswith('1999-025') else 'Iridium-Cosmos debris' if intl[:8] in('1993-036','1997-051') else 'Other debris')
    else: gi=NAMES.index('Unidentified')
    cnt[NAMES[gi]]+=1
    num=lambda x:float(x) if x else 0
    rcs=s.get('RCS','')
    rows.append([int(k),g['OBJECT_NAME'],intl,t,s.get('OWNER','') or 'UNK',s.get('LAUNCH_DATE',''),ops,gi,round(num(rcs),3) if rcs else None,
      round(ts(g['EPOCH']),3),num(g['MEAN_MOTION']),num(g['ECCENTRICITY']),num(g['INCLINATION']),num(g['RA_OF_ASC_NODE']),
      num(g['ARG_OF_PERICENTER']),num(g['MEAN_ANOMALY']),num(g['BSTAR']),num(g['MEAN_MOTION_DOT']),num(g['MEAN_MOTION_DDOT']),s.get('LAUNCH_SITE','')])
rows.sort(key=lambda r:r[0])
with open(OUT,'w') as f:
    f.write('[\n'+',\n'.join(json.dumps(r,separators=(',',':')) for r in rows)+'\n]\n')
print(len(rows),'objects'); print(json.dumps(NAMES))
for nm in NAMES: print(f'  {nm}: {cnt[nm]}')
print('owners',collections.Counter(r[4] for r in rows).most_common(12))
ep=sorted(r[9] for r in rows); print('epoch median',datetime.datetime.utcfromtimestamp(ep[len(ep)//2]),'newest',datetime.datetime.utcfromtimestamp(ep[-1]))
print('size',os.path.getsize(OUT))
