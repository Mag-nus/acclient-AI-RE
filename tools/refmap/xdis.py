import sys,subprocess,os
from lib import *
def dis(tag,va,n):
    p=P13 if tag=='13' else P15
    b=open(p,'rb').read()
    tmp=os.path.join(S,'_dis_%d.bin'%os.getpid())
    open(tmp,'wb').write(b[va-BASE:va-BASE+n])
    out=subprocess.run(['objdump','-D','-b','binary','-m','i386','-M','intel','--adjust-vma=0x%X'%va,tmp],capture_output=True,text=True).stdout
    os.remove(tmp)
    return '\n'.join(out.splitlines()[7:])
if __name__=='__main__':
    print(dis(sys.argv[1],int(sys.argv[2],16),int(sys.argv[3],0)))
