"""Offline inspection only: never loads/executes updater code or opens hardware.
Container transform and layout based on pok3r-custom/pok3rtool package.py
and cykb.py (read 2026-11-30). Binary outputs are analysis copies, not flash
artifacts and not evidence that the image is safe to install.
"""
from pathlib import Path
import struct, hashlib, re, json
BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'static'
META_LEN=11416
KEY=[0xe7c29474,0x79084b10,0x53d54b0d,0xfc1e8f32,0x48e81a9b,0x773c808e,0xb7483552,0xd9cb8c76,0x2a8c8bc6,0x0967ada8,0xd4520f5c,0xd0c3279d,0xeac091c5]
def decode(data):
 b=bytearray(data)
 for i in range(4,len(b),5): b[i-4],b[i]=b[i],b[i-4]
 for i in range(1,len(b),2): b[i-1],b[i]=b[i],b[i-1]
 return bytes(((((x-7)<<4)+(x>>4))&255) for x in b)
def xor(data):
 assert len(data)%4==0
 return b''.join(struct.pack('<I',v[0]^KEY[i%13]) for i,v in enumerate(struct.iter_unpack('<I',data)))
def wstr(b): return b.decode('utf-16le',errors='replace').split('\0')[0]
def sha(b): return hashlib.sha256(b).hexdigest()
records=[]
for p in sorted((BASE/'official/unpacked').rglob('*.exe')):
 b=p.read_bytes();m=decode(b[-META_LEN:]);assert m[-13:]==b'.maaV106\0\0\0\0\0'
 device=struct.unpack_from('<IHH'+'I'*24,m,0)
 layouts=[]
 for s in range(5):
  pos=520+s*1760
  desc=wstr(m[pos:pos+520]);ver=wstr(m[pos+520:pos+1040])
  for j in range(9):
   lp=pos+1040+j*80; fs,vs=struct.unpack_from('<II',m,lp)
   if fs: layouts.append({'section':s,'layout':j,'description':desc,'version':ver,'firmware_size':fs,'version_size':vs,'layout_name':wstr(m[lp+8:lp+68])})
 total=META_LEN+sum(x['firmware_size']+x['version_size'] for x in layouts);pos=len(b)-total
 record={'exe':str(p.relative_to(BASE)),'exe_sha256':sha(b),'container':'maaV106','metadata_size':META_LEN,'payload_start':hex(pos),'device_fields':[hex(x) for x in device],'layouts':layouts}
 for idx,l in enumerate(layouts):
  fs,vs=l['firmware_size'],l['version_size'];pkg=decode(b[pos:pos+fs]);fw=xor(pkg);pos+=fs;info=decode(b[pos:pos+vs]);pos+=vs
  stem=('alpha_'+l['description'].replace(' ','_')+'_'+l['version'])
  (OUT/(stem+'.payload.dat')).write_bytes(fw);(OUT/(stem+'.version.dat')).write_bytes(info)
  l['decoded_sha256']=sha(fw);l['payload_file']=stem+'.payload.dat';l['first_16_words']=[hex(x[0]) for x in struct.iter_unpack('<I',fw[:64])]
  l['roundtrip_xor_verified']=xor(fw)==pkg
  l['strings_ascii']=[{'offset':hex(x.start()),'value':x.group().decode()} for x in re.finditer(rb'[\x20-\x7e]{5,}',fw) if re.search(rb'MISTEL|MD600|ALPHA|HT32|HOLTEK|BK32|TLSR|NRF|CYKB|V[0-9]\.',x.group(),re.I)]
  l['strings_utf16']=[{'offset':hex(x.start()),'value':wstr(x.group())} for x in re.finditer(rb'(?:[\x20-\x7e]\0){3,}',fw)]
  usb=[]
  for k in range(len(fw)-18):
   if fw[k:k+2]==b'\x12\x01' and fw[k+7] in [8,16,32,64] and fw[k+17] in [1,2,3,4]:
    usb.append({'offset':hex(k),'raw':fw[k:k+18].hex(),'vid':hex(struct.unpack_from('<H',fw,k+8)[0]),'pid':hex(struct.unpack_from('<H',fw,k+10)[0])})
  l['candidate_usb_device_descriptors']=usb
 records.append(record)
(OUT/'inspection.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(records,ensure_ascii=False,indent=2))
