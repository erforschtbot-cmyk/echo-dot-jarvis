"""TECHO5 native single-device views. Only typed catalog targets may write."""
import asyncio, colorsys, hashlib, json, math, os, re, secrets, time
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import urlopen
import aioesphomeapi as api
import tess_light as light

CONFIG = Path(os.getenv('TESSERA_MAP', '~/.config/echo-dot-jarvis/tessera.json')).expanduser()
UNITS = {'°C':'temperature','°F':'temperature','W':'power','kW':'power','Wh':'energy','kWh':'energy',
         'A':'current','mA':'current','V':'voltage','lx':'illuminance','lux':'illuminance','hPa':'pressure',
         'ppm':'carbon_dioxide','%':'humidity','Pa':'pressure','mbar':'pressure','mm':'precipitation'}
LABEL = {'temperature':'Temperatur','humidity':'Feuchte','power':'Leistung','current':'Strom',
         'voltage':'Spannung','energy':'Energie','battery':'Batterie','illuminance':'Helligkeit',
         'pressure':'Luftdruck','carbon_dioxide':'CO₂','setpoint':'Sollwert'}

def number(v):
    return type(v) in (float,int) and math.isfinite(v)

def io(target, value=None):
    base=os.getenv('IOBROKER_URL','http://127.0.0.1:8087').rstrip('/')
    path=('/get/' if value is None else '/set/')+quote(target,safe='')
    if value is not None:
        path+='?'+urlencode({'value':str(value).lower() if type(value) is bool else value})
    with urlopen(base+path,timeout=4) as r:
        return json.load(r)

def select(out, devices):
    if not CONFIG.exists() or not out.get('ok') or out.get('dry_run') or out.get('group'):
        return
    name=out.get('device'); dp=out.get('datapoint')
    if not name or not dp:return
    rows=[d for d in devices if d.get('name')==name and not d.get('deleted') and not d.get('broken')
          and dp in (d.get('capTargets') or {}).values()]
    if len(rows)!=1:return
    targets=rows[0]['capTargets']
    cfg=json.loads(CONFIG.read_text())
    mapping=targets if cfg.get('catalog') is True else cfg.get('devices',{}).get(name)
    if not mapping or dp not in mapping.values() or not all(v and targets.get(k)==v for k,v in mapping.items()):return
    if out.get('query'):
        if out.get('stale') or not number(out.get('value')):return
        keys=[k for k,t in mapping.items() if t==dp and k not in ('onoff','brightness','color','colortemp','armState')]
        if not keys:return
        if not ('setpoint' in mapping and keys[0] in ('temperature','setpoint')):
            return View(name,{keys[0]:dp},True,cfg)
    return View(name,mapping,False,cfg)

class View:
    def __init__(self,name,targets,readonly,cfg):
        self.name=name;self.targets=targets;self.readonly=readonly;self.cfg=cfg
        self.key=hashlib.sha256(json.dumps([name,targets,readonly],sort_keys=True).encode()).hexdigest()[:14]
        self.routes={}

    def tiles(self):
        data={}
        for k,t in self.targets.items():
            try:data[k]=io(t)
            except Exception:continue
        vals={k:x.get('val') for k,x in data.items()}
        meta={k:x.get('common') or {} for k,x in data.items()}
        tiles=[];routes={}
        def add(kind,key,name,state,attrs,allowed=None):
            if len(tiles)>=4:return
            entity=kind+'.echo_'+self.key+'_'+str(len(tiles))
            if allowed and not self.readonly:routes[entity]=(kind,allowed)
            tiles.append(dict(op='state',i=len(tiles),entity=entity,name=name,state=str(state),a=dict(attrs,friendly_name=name)))
        def writable(k):return meta.get(k,{}).get('write') is True and not self.readonly
        on=vals.get('onoff');sw=meta.get('onoff',{})
        if type(on) is int and on in (0,1) and sw.get('type')=='boolean':on=bool(on)
        if type(on) is bool and writable('onoff') and sw.get('type')=='boolean' and sw.get('role') not in ('button','indicator'):
            attrs={};modes=[];allowed={'onoff':True};dim=vals.get('brightness');dm=meta.get('brightness',{})
            if writable('brightness') and number(dim) and 0<=dim<=100 and dm.get('min')==0 and dm.get('max')==100:
                attrs['brightness']=round(dim*255/100);modes.append('brightness');allowed['brightness']=True
            if writable('color') and re.fullmatch('#[a-fA-F0-9]{6}',str(vals.get('color'))):
                h,s,_=colorsys.rgb_to_hsv(*(i/255 for i in bytes.fromhex(vals['color'][1:])))
                attrs.update(hs_color=[round(h*360),round(s*100)],min_color_temp_kelvin=2200,max_color_temp_kelvin=6500)
                modes=['hs','color_temp'];allowed['color']=True
            if modes:attrs['supported_color_modes']=modes
            add('light' if modes or sw.get('role')=='switch.light' else 'switch','onoff',self.name,'on' if on else 'off',attrs,allowed)
        sp=vals.get('setpoint');m=meta.get('setpoint',{});lo=m.get('min');hi=m.get('max');step=m.get('step')
        climate=False
        if writable('setpoint') and m.get('unit')=='°C' and all(number(x) for x in (lo,hi,step,sp)) and lo<hi and lo<=sp<=hi and step>0:
            attrs=dict(temperature=sp,min_temp=lo,max_temp=hi,target_temp_step=step,temperature_unit='°C')
            if number(vals.get('temperature')) and meta['temperature'].get('unit')=='°C':attrs['current_temperature']=vals['temperature']
            add('climate','setpoint',self.name+' · Soll','auto',attrs,{'setpoint':(lo,hi,step)})
            climate=True
        for k,v in vals.items():
            if k in ('onoff','brightness','color','colortemp','armState') or (k=='setpoint' and climate):continue
            m=meta[k];unit=m.get('unit') or '';role=m.get('role','') or ''
            if type(v) is bool and k in ('motion','door','window','presence','moisture','occupancy','opening','connectivity'):
                add('binary_sensor',k,self.name,'on' if v else 'off',dict(device_class=k));continue
            if type(v) is bool:
                add('binary_sensor',k,self.name if len(vals)==1 else k,'on' if v else 'off',{})
                continue
            if not number(v):continue
            cls=UNITS.get(unit,'')
            if unit=='%':cls='battery' if 'battery' in k.lower()+role else 'humidity' if 'humid' in k.lower()+role else ''
            if not unit and k in ('illuminance','lux'):cls,unit='illuminance','lx'
            if not cls and not unit and k!='setpoint':continue
            label=LABEL.get('setpoint' if k=='setpoint' else cls,k)
            add('sensor',k,self.name if len(vals)==1 else label,round(v,2),dict(device_class=cls,unit_of_measurement=unit))
        if not tiles:raise ValueError('no usable state')
        self.routes=routes
        return tiles

    def decode(self,event):
        entity=event.data.get('entity_id');route=self.routes.get(entity)
        if not route or event.is_event or self.readonly:return
        kind,allowed=route
        if event.service==kind+'.toggle' and 'onoff' in allowed:return ('toggle',None)
        if kind=='light':
            cmd=light.decode(event,entity)
            if cmd and cmd[0] in allowed:return cmd
        if kind=='climate' and event.service=='climate.set_temperature':
            s=event.data_template.get('temperature','').strip()
            if not (s.startswith('{{') and s.endswith('}}')):return
            v=json.loads(s[2:-2]);lo,hi,step=allowed['setpoint']
            if number(v) and lo<=v<=hi and abs((v-lo)/step-round((v-lo)/step))<1e-5:return ('setpoint',v)

    def change(self,cmd):
        if self.readonly:raise PermissionError('sensor')
        k,v=cmd
        if k!='setpoint':
            on=io(self.targets['onoff'])['val']
            if on not in (0,1):raise ValueError('switch state unavailable')
            if k=='toggle':k,v='onoff',not bool(on)
            if k in ('brightness','color') and not on:io(self.targets['onoff'],True)
        io(self.targets[k],v)
        for delay in (.18,.35,.55):
            time.sleep(delay);actual=io(self.targets[k])['val']
            if actual==v or str(actual).lower()==str(v).lower():break
        print('Tessera touch',k,v,'readback',actual,flush=True)
