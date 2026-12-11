"""Reproducible, source-backed climate imports. Never turn missing data into observations."""
import argparse
import calendar
import hashlib
import html
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import statistics

from src.db.database import BASE_DIR, get_db

DATA = Path(BASE_DIR) / 'data' / 'climate'
OFFICIAL = '1_VERIFIED_OFFICIAL'
DERIVED = '3_DERIVED_ANALYTICAL'
URLS = {
    'oni.txt': 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt',
    'roni.txt': 'https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt',
    'dmi.txt': 'https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data',
    'advisory.html': 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml',
    'bom.html': 'https://www.bom.gov.au/climate/enso/',
}
SEASONS = ['DJF','JFM','FMA','MAM','AMJ','MJJ','JJA','JAS','ASO','SON','OND','NDJ']

def plain_html(raw):
    return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', raw))).strip()

def parse_seasonal(raw, as_of, metric):
    """Index seasons by their centre month; require the entire season to have elapsed."""
    rows=[]
    for line in raw.splitlines():
        fields=line.split()
        if len(fields)<3 or fields[0] not in SEASONS: continue
        year,month=int(fields[1]),SEASONS.index(fields[0])+1
        end_month=month%12+1;end_year=year+(month==12)
        end=date(end_year,end_month,calendar.monthrange(end_year,end_month)[1])
        value=float(fields[-1])
        if year>=2018 and end<=as_of and math.isfinite(value) and abs(value)<20:
            rows.append({'metric':metric,'period':f'{year}-{month:02d}', 'season':f'{fields[0]} {year}',
                         'period_end':end.isoformat(),'value':value,'aggregation':'3-month seasonal mean','units':'°C'})
    if not rows: raise ValueError(f'No valid {metric} observations')
    return rows

def parse_dmi(raw, as_of):
    rows=[]
    for line in raw.splitlines():
        fields=line.split()
        if len(fields)!=13 or not fields[0].isdigit(): continue
        year=int(fields[0])
        for month,token in enumerate(fields[1:],1):
            value=float(token);end=date(year,month,calendar.monthrange(year,month)[1])
            if year>=2018 and end<=as_of and math.isfinite(value) and abs(value)<20:
                rows.append({'metric':'DMI','period':f'{year}-{month:02d}','period_end':end.isoformat(),
                             'value':value,'units':'°C','aggregation':'monthly mean'})
    return rows

def parse_advisory(raw, as_of):
    text=plain_html(raw)
    match=re.search(r'(\d{1,2} [A-Z][a-z]+ \d{4})',text)
    if not match: raise ValueError('NOAA advisory date not found')
    issued=datetime.strptime(match[1],'%d %B %Y').date()
    if issued>as_of: raise ValueError('Advisory issue date is later than the requested snapshot')
    status=re.search(r'ENSO Alert System Status:\s*(El Niño Advisory|La Niña Advisory|[^.]+?)(?: Synopsis:)',text)
    if not status: raise ValueError('NOAA ENSO status not recognized; keep previous snapshot')
    label=status[1].strip()
    if 'El Niño Advisory' in label and 'La Niña Advisory' not in label:phase='El Niño'
    elif 'La Niña Advisory' in label and 'El Niño Advisory' not in label:phase='La Niña'
    elif label in ('Not Active','El Niño Watch','La Niña Watch'):phase='ENSO-neutral'
    else:raise ValueError('Unrecognized or contradictory ENSO advisory status')
    synopsis=re.search(r'Synopsis:\s*(.*?)(?: During | In | [A-Z][a-z]+ continued)',text)
    return {'issued_date':issued.isoformat(),'enso_phase':phase,'advisory_status':label,
            'outlook':synopsis[1].strip() if synopsis else 'See the official ENSO advisory.',
            'source_url':URLS['advisory.html']}

def regional_summary(region, source_dir, month):
    recent=json.loads((source_dir/region['sources']['recent']['file']).read_text())
    baseline=json.loads((source_dir/region['sources']['baseline']['file']).read_text())
    daily=recent['daily'];ref=baseline['daily']
    expected=calendar.monthrange(int(daily['time'][0][:4]),month)[1]
    if len(daily['time'])!=expected or len(set(daily['time']))!=expected:
        raise ValueError('Incomplete recent weather month')
    for key in ['precipitation_sum','temperature_2m_mean','temperature_2m_max']:
        if len(daily[key])!=expected or any(v is None or not math.isfinite(v) for v in daily[key]):
            raise ValueError(f'Incomplete weather values: {key}')
    totals=[];temps=[]
    for year in range(1991,2021):
        ix=[i for i,t in enumerate(ref['time']) if t.startswith(f'{year}-{month:02d}')]
        if len(ix)!=calendar.monthrange(year,month)[1]:continue
        if any(ref[k][i] is None for i in ix for k in ['precipitation_sum','temperature_2m_mean']):continue
        totals.append(sum(ref['precipitation_sum'][i] for i in ix))
        temps.append(statistics.mean(ref['temperature_2m_mean'][i] for i in ix))
    if len(totals)<25:raise ValueError('Insufficient climatology years')
    rain=sum(daily['precipitation_sum']);temp=statistics.mean(daily['temperature_2m_mean'])
    std=statistics.stdev(totals)
    sigma=(rain-statistics.mean(totals))/std if std>1e-6 else 0.0
    flood=min(1,max(0, max(daily['precipitation_sum'])/100))
    heat=sum(t>=40 for t in daily['temperature_2m_max'])/expected
    return {**{k:region[k] for k in ['name','state','lat','lon']},'period':daily['time'][0][:7],
            'period_start':daily['time'][0],'period_end':daily['time'][-1],
            'rainfall_mm':round(rain,2),'temperature_c':round(temp,2),
            'rainfall_anomaly_sigma':round(sigma,3),'temperature_anomaly_c':round(temp-statistics.mean(temps),3),
            'flood_exposure_idx':round(flood,3),'heatwave_exposure_idx':round(heat,3),
            'cyclone_port_exposure_idx':None,'baseline_years':len(totals),
            'source_url':region['sources']['recent']['url'],
            'source':'Open-Meteo / Copernicus ERA5 reanalysis; 1991–2020 same-calendar-month baseline',
            'data_classification':DERIVED,
            'methodology':'Flood proxy = max daily rainfall / 100 mm, capped at 1. Heat proxy = fraction of days with maximum >=40 °C. Cyclone exposure unavailable; no cyclone warning inferred.'}

def build_snapshot(as_of):
    source_dir=DATA/'sources';manifest={}
    for name,url in URLS.items():
        raw=(source_dir/name).read_bytes()
        manifest[name]={'url':url,'sha256':hashlib.sha256(raw).hexdigest()}
    text=lambda name:(source_dir/name).read_text(encoding='utf-8-sig')
    advisory=parse_advisory(text('advisory.html'),as_of)
    oni=parse_seasonal(text('oni.txt'),as_of,'ONI');roni=parse_seasonal(text('roni.txt'),as_of,'RONI')
    dmi=parse_dmi(text('dmi.txt'),as_of)
    bom=plain_html(text('bom.html'))
    issued_match=re.search(r'Issued (\d{1,2} [A-Z][a-z]+ \d{4})',bom)
    if not issued_match: raise ValueError('BOM issue date missing')
    bom_issue=datetime.strptime(issued_match[1],'%d %B %Y').date()
    if bom_issue>as_of:raise ValueError('BOM bulletin is later than snapshot date')
    week=re.search(r'week ending (\d{1,2} [A-Z][a-z]+ \d{4})',bom)
    week_end=datetime.strptime(week[1],'%d %B %Y').date() if week else None
    if not week_end or week_end>as_of:raise ValueError('Invalid BOM observation week')
    def value(pattern):
        match=re.search(pattern,bom,re.I)
        if not match:raise ValueError('BOM observation not found: '+pattern)
        return float(match[1].replace('−','-').replace('–','-'))
    weekly_dmi=value(r'weekly IOD index is ([+−–\-]?\d+(?:\.\d+)?)')
    soi=value(r'30-day value of the Southern Oscillation Index[^.]*? is ([+−–\-]?\d+(?:\.\d+)?)')
    metadata=lambda metric,v,agg:{'metric':metric,'value':v,'period':week_end.isoformat(),
                                'period_end':week_end.isoformat(),'units':'°C' if metric=='DMI' else 'Troup SOI',
                                'aggregation':agg,'source_url':URLS['bom.html'],'source_sha256':manifest['bom.html']['sha256']}
    current_dmi=metadata('DMI',weekly_dmi,'weekly mean')
    current_soi=metadata('SOI',soi,'30-day mean')
    for metric,rows,file in [('ONI',oni,'oni.txt'),('RONI',roni,'roni.txt'),('DMI',dmi,'dmi.txt')]:
        for row in rows:row.update(source_url=URLS[file],source_sha256=manifest[file]['sha256'])
    index_rows=oni+roni+dmi+[current_dmi,current_soi]
    regions=json.loads((DATA/'regions.json').read_text())
    summaries=[]
    for region in regions:
        recent=json.loads((source_dir/region['sources']['recent']['file']).read_text())
        month=int(recent['daily']['time'][0][5:7])
        summary=regional_summary(region,source_dir,month)
        if date.fromisoformat(summary['period_end'])>as_of:raise ValueError('Future regional observations')
        summaries.append(summary)
        for desc in region['sources'].values():
            raw=(source_dir/desc['file']).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=desc['sha256']:raise ValueError('Regional source checksum mismatch')
            manifest[desc['file']]=desc
    current={**advisory,'oni_enso_index':oni[-1]['value'],'oni_season':oni[-1]['season'],
             'oni_period_end':oni[-1]['period_end'],'roni_index':roni[-1]['value'],
             'roni_season':roni[-1]['season'],'period_month':oni[-1]['period'],
             'iod_dmi_index':weekly_dmi,'soi_index':soi,'dmi_observation':current_dmi,
             'soi_observation':current_soi,'data_classification':OFFICIAL}
    # Historical seasonal labels are index threshold descriptions, not official advisories.
    dmi_by_month={r['period']:r['value'] for r in dmi}
    roni_by_month={r['period']:r['value'] for r in roni}
    historical=[{'period_month':r['period'],'oni_enso_index':r['value'],'roni_index':roni_by_month.get(r['period']),
                 'iod_dmi_index':dmi_by_month.get(r['period']),'season':r['season'],
                 'data_classification':OFFICIAL} for r in oni]
    return {'snapshot_date':as_of.isoformat(),'current_signal':current,'historical_series':historical,
            'index_values':index_rows,'regional_weather':summaries,'sources':manifest,
            'forecast_horizon_1_6m':[],
            'outlook':{'issued_date':advisory['issued_date'],'summary':advisory['outlook'],'source_url':advisory['source_url'],
                       'note':'Official qualitative outlook. No monthly point forecasts or confidence bands have been invented.'}}

def apply_snapshot(db=None, snapshot=None):
    db=db or get_db()
    if snapshot is None:
        path=DATA/'snapshot.json'
        if not path.exists():return {'status':'no_verified_snapshot'}
        snapshot=json.loads(path.read_text(encoding='utf-8'))
    db.run_migrations()
    now=datetime.now(timezone.utc).isoformat()
    with db.connect() as conn:
        existing=conn.execute('SELECT payload_json FROM climate_snapshots WHERE snapshot_date=?',(snapshot['snapshot_date'],)).fetchone()
        encoded=json.dumps(snapshot,ensure_ascii=False,sort_keys=True)
        mixed=conn.execute("SELECT COUNT(*) FROM railway_segments WHERE source NOT LIKE 'NOAA ONI + BOM DMI%'").fetchone()[0]
        if existing and existing[0]==encoded and not mixed:return {'status':'already_current'}
        newest=conn.execute('SELECT MAX(snapshot_date) FROM climate_snapshots').fetchone()[0]
        if newest and newest>snapshot['snapshot_date']:return {'status':'older_snapshot_ignored'}
        conn.execute('INSERT OR REPLACE INTO climate_snapshots VALUES (?,?,?,?,?)',
                     (snapshot['snapshot_date'],snapshot['current_signal']['issued_date'],snapshot['current_signal']['enso_phase'],encoded,now))
        for r in snapshot['index_values']:
            conn.execute('INSERT OR REPLACE INTO climate_index_values VALUES (?,?,?,?,?,?,?,?)',
                         (r['metric'],r['period'],r['value'],r['units'],r['aggregation'],r['source_url'],r['source_sha256'],now))
        # Preserve operational records and archived synthetic climate series.
        for r in snapshot['regional_weather']:
            conn.execute('''UPDATE climate_observations SET period_month=?, rainfall_mm=?,rainfall_anomaly_sigma=?,
              temperature_c=?,temperature_anomaly_c=?,flood_exposure_idx=?,heatwave_exposure_idx=?,
              cyclone_port_exposure_idx=0.5,source=?,data_classification=?,last_updated=? WHERE region_name=?''',
              (r['period'],r['rainfall_mm'],r['rainfall_anomaly_sigma'],r['temperature_c'],r['temperature_anomaly_c'],
               r['flood_exposure_idx'],r['heatwave_exposure_idx'],r['source'],DERIVED,now,r['name']))
        current=snapshot['current_signal']
        segments=[dict(r) for r in conn.execute('SELECT * FROM railway_segments')]
        for seg in segments:
            region=min(snapshot['regional_weather'],key=lambda r:(r['lat']-seg['latitude'])**2+(r['lon']-seg['longitude'])**2)
            seg.update(enso_index=current['oni_enso_index'],enso_state=current['enso_phase'],iod_index=current['iod_dmi_index'],
                       rainfall=region['rainfall_mm'],rainfall_anomaly=region['rainfall_anomaly_sigma'],
                       temperature=region['temperature_c'],temperature_anomaly=region['temperature_anomaly_c'],heat_exposure=region['heatwave_exposure_idx'])
        from src.predict import predict_batch
        import pandas as pd
        inferred=predict_batch(pd.DataFrame(segments))
        for r in inferred.to_dict('records'):
            conn.execute('''UPDATE railway_segments SET enso_index=?,enso_state=?,iod_index=?,rainfall=?,rainfall_anomaly=?,
             temperature=?,temperature_anomaly=?,heat_exposure=?,risk_score=?,risk_level=?,source=?,last_updated=? WHERE segment_id=?''',
             (r['enso_index'],r['enso_state'],r['iod_index'],r['rainfall'],r['rainfall_anomaly'],r['temperature'],r['temperature_anomaly'],
              r['heat_exposure'],r['pred_risk_score'],r['pred_risk_level'],
              'NOAA ONI + BOM DMI; nearest regional ERA5 monthly climate; remaining features demonstration; model uncalibrated for updated data',now,r['segment_id']))
    from src.services.risk_engine import recompute_all_route_risks
    recompute_all_route_risks(db)
    return {'status':'updated','phase':current['enso_phase'],'index_records':len(snapshot['index_values']),
            'regions':len(snapshot['regional_weather']),'railway_segments':len(segments)}

def get_verified_climate(db=None, as_of=None):
    db=db or get_db();as_of=as_of or datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
    row=db.query_one('SELECT payload_json FROM climate_snapshots WHERE snapshot_date<=? ORDER BY snapshot_date DESC LIMIT 1',(as_of.isoformat(),))
    if not row:return None
    payload=json.loads(row['payload_json'])
    age=(as_of-date.fromisoformat(payload['current_signal']['issued_date'])).days
    payload['current_signal']['stale']=age>45
    payload['current_signal']['age_days']=age
    return payload

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of',type=date.fromisoformat,default=datetime.now(timezone(timedelta(hours=5,minutes=30))).date())
    parser.add_argument('--download',action='store_true',help='Refresh official indices and the latest complete regional weather month before importing')
    args=parser.parse_args()
    if args.download:
        from src.db.climate_download import download_sources
        download_sources(args.as_of)
    snapshot=build_snapshot(args.as_of)
    # Build/validate everything before saving the snapshot or mutating the DB.
    result=apply_snapshot(snapshot=snapshot)
    (DATA/'snapshot.json').write_text(json.dumps(snapshot,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
