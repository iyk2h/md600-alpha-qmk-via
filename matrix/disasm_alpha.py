from pathlib import Path
import sys, struct, json
sys.path.insert(0,str(Path(__file__).resolve().parent/'deps'))
from capstone import *
from capstone.arm import *
ROOT=Path(__file__).resolve().parents[1]
BASE=0x3200
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS|CS_MODE_LITTLE_ENDIAN)
md.detail=True;md.skipdata=True
for side,pat in [('L','alpha_MD600_Alpha_L*.payload.dat'),('R','alpha_MD600_Alpha_R*.payload.dat')]:
    p=next((ROOT/'static').glob(pat));b=p.read_bytes();lines=[];insns=[]
    for i in md.disasm(b,BASE):
        s=f'{i.address:08x}: {i.bytes.hex():10} {i.mnemonic:8} {i.op_str}'
        lit=None
        if i.id and i.mnemonic=='ldr' and len(i.operands)>1 and i.operands[1].type==ARM_OP_MEM and i.operands[1].mem.base==ARM_REG_PC:
            addr=((i.address+4)&~3)+i.operands[1].mem.disp
            if 0<=addr-BASE<=len(b)-4:
                lit=struct.unpack_from('<I',b,addr-BASE)[0]
                s+=f' ; [{addr:08x}] = 0x{lit:08x}'
        lines.append(s);insns.append({'address':i.address,'text':s,'literal':lit})
    (ROOT/'matrix'/f'{side}.s').write_text('\n'.join(lines)+'\n')
    (ROOT/'matrix'/f'{side}.json').write_text(json.dumps(insns))
    print(side)
    for n,i in enumerate(insns):
        if i['literal'] is not None and 0x400b0000<=i['literal']<0x400b8000:
            print('\n'.join(lines[max(n-3,0):n+5]))
