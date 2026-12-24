"""Reject local slice copies contradicted by native planned material metadata.

This is an additional filter, never proof of identity. Existing preview,
model/layer, distinct-command and job guards remain mandatory. Slot colours,
remaining time, file age and names are not used to choose a toolpath.
"""
import math,re

def number(value):
 if isinstance(value,bool):return None
 try:value=float(value)
 except (TypeError,ValueError):return None
 return value if math.isfinite(value) and value>=0 else None

def describe(text):
 # Bounded metadata scanning, including slicers which put settings at the end.
 sample=text if len(text)<=4_000_000 else text[:2_000_000]+'\n'+text[-2_000_000:]
 declarations={};tags={};conflict=False
 for match in re.finditer(r'^;\s*(filament used \[g\]|total filament used \[g\]|filament_colou?r|filament_type)\s*=\s*([^\r\n]*)',sample,re.M):
  key,value=match.groups();declarations.setdefault(key,set()).add(value.strip())
 if any(len(values)>1 for values in declarations.values()):return dict(available=False,reason='conflicting-material-metadata')
 values={k:next(iter(v)) for k,v in declarations.items()}
 for match in re.finditer(r'^;\s*<filament\s+([^\r\n>]{1,2000})/?>',sample,re.M):
  attrs=dict(re.findall(r'([a-z_]+)=[\"\x27]([^\"\x27]*)[\"\x27]',match[1]));tool=attrs.get('id','')
  if not tool.isdigit() or not 1<=int(tool)<=16:continue
  tool=int(tool)-1
  if tool in tags and tags[tool]!=attrs:conflict=True
  tags[tool]=attrs
 if conflict:return dict(available=False,reason='conflicting-material-tags')
 raw=values.get('filament used [g]');grams=None
 if raw is not None:
  grams=[number(v.strip()) for v in raw.split(',')]
  if not 1<=len(grams)<=16 or None in grams:return dict(available=False,reason='invalid-material-metadata')
 colors=next((values[k].split(';') for k in ('filament_colour','filament_color') if k in values),[])
 types=values.get('filament_type','').split(';')
 tools={i for i,g in enumerate(grams or []) if g>0} if grams is not None else {i for i,t in tags.items() if (number(t.get('used_g')) or 0)>0}
 rows=[]
 for tool in sorted(tools):
  tag=tags.get(tool,{})
  rows.append(dict(tool=tool,grams=grams[tool] if grams is not None else number(tag.get('used_g')),color=(tag.get('color') or (colors[tool] if tool<len(colors) else '')).strip().upper(),material=(tag.get('type') or (types[tool] if tool<len(types) else '')).strip().upper()))
 total=number(values.get('total filament used [g]'))
 # Header arrays describe total per tool; embedded tags can describe object-only
 # usage (84.54g vs 84.60g in the supplied file). Prefer the complete array.
 if grams is not None and total is not None and abs(sum(grams)-total)>.05:return dict(available=False,reason='inconsistent-material-total')
 return dict(available=bool(rows),rows=rows,total=total)

def conflicts(text,reading):
 planned=reading.get('planned') or []
 if not isinstance(planned,list) or any(not isinstance(v,dict) for v in planned):return []
 expected={}
 for item in planned:
  tool=item.get('tool');grams=number(item.get('grams'))
  if type(tool) is not int or not 0<=tool<16 or tool in expected:return []
  if grams is None or grams>0:expected[tool]=item
 info=describe(text) if expected else dict(available=False)
 if not info['available']:return []
 rows={row['tool']:row for row in info['rows']};reasons=[]
 if set(rows)!=set(expected):return ['planned-material-tools']
 total=info.get('total')
 repeated=total is not None and total>0 and len(expected)>1 and all(number(i.get('grams')) is not None and abs(number(i['grams'])-total)<=.05 for i in expected.values())
 for tool,row in rows.items():
  item=expected[tool];grams=number(item.get('grams'))
  if grams is not None and row['grams'] is not None and not repeated and abs(grams-row['grams'])>.05:reasons.append('planned-material-grams')
  for key in ('color','material'):
   a=str(item.get(key) or '').strip().upper();b=row[key]
   if a and b and a!=b:reasons.append('planned-material-'+key)
 return sorted(set(reasons))
