"""Download source data with TLS verification, caching, and bounded rate-limit retries."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

def download(url, path, cached=False):
    path=Path(path)
    if cached and path.exists():return
    temporary=path.with_suffix(path.suffix+'.tmp')
    for attempt in range(3):
        try:
            try:
                with urllib.request.urlopen(url,timeout=90) as response:raw=response.read()
                temporary.write_bytes(raw)
            except urllib.error.URLError:
                if os.name!='nt':raise
                # Windows fallback still validates certificates using its system store.
                command="Invoke-WebRequest -Uri '"+url.replace("'","''")+"' -OutFile '"+str(temporary.resolve()).replace("'","''")+"' -ErrorAction Stop"
                completed=subprocess.run(['powershell.exe','-NoProfile','-Command',command],capture_output=True,timeout=120)
                if completed.returncode:raise RuntimeError('Source download failed; retry later: '+url.split('?')[0])
            if path.suffix=='.json':
                parsed=json.loads(temporary.read_text(encoding='utf-8-sig'))
                if 'daily' not in parsed:raise ValueError('Weather response contains no daily data')
            temporary.replace(path)
            return
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
            if attempt==2:raise
            time.sleep(20)

def download_sources(as_of):
    from src.db.climate_sync import DATA, URLS
    from src.db.database import get_db
    folder=DATA/'sources';folder.mkdir(parents=True,exist_ok=True)
    for name,url in URLS.items():download(url,folder/name)
    # ERA5 publication lags observations. Import the latest fully available month.
    available=as_of-timedelta(days=7)
    end=available.replace(day=1)-timedelta(days=1)
    start=end.replace(day=1)
    regions=get_db().query_all('SELECT region_name,state,latitude,longitude FROM climate_observations ORDER BY observation_id')
    if not regions:raise ValueError('Seed the project network before downloading regional climate')
    manifest=[]
    for index,r in enumerate(regions):
        region={'name':r['region_name'],'state':r['state'],'lat':r['latitude'],'lon':r['longitude'],'sources':{}}
        for kind,first,last in [('baseline','1991-01-01','2020-12-31'),('recent',start.isoformat(),end.isoformat())]:
            query=urllib.parse.urlencode({'latitude':r['latitude'],'longitude':r['longitude'],'start_date':first,'end_date':last,
                    'daily':'temperature_2m_mean,temperature_2m_max,precipitation_sum','timezone':'Asia/Kolkata','models':'era5'})
            url='https://archive-api.open-meteo.com/v1/archive?'+query
            name=f"region-{index}-baseline.json" if kind=='baseline' else f"region-{index}-{start:%Y-%m}.json"
            download(url,folder/name,cached=True)
            region['sources'][kind]={'url':url,'file':name,'sha256':hashlib.sha256((folder/name).read_bytes()).hexdigest()}
        manifest.append(region)
    (DATA/'regions.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
