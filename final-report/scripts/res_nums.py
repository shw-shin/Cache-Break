import csv,glob,statistics as st,sys,os
base=sys.argv[1]
P={'i7':('results-i7',8),'clear':('results-clear',8),'rpi5':('results-rpi',8),'m3':('results-m3',16),'m1':('results-m1',16)}
def load(d,m):
    f=[x for x in glob.glob(os.path.join(base,'results-data',d,'*.csv')) if f'_m{m}_' in os.path.basename(x)][0]
    D={}
    for line in open(f):
        if line.startswith('#') or line.startswith('size'): continue
        r=line.strip().split(',')
        if len(r)<10: continue
        D.setdefault((int(r[0]),int(r[3])),[]).append(float(r[7]))
    return {k:st.median(v) for k,v in D.items()}
for p,(d,ls) in P.items():
    m0,m1,m2=load(d,0),load(d,1),load(d,2)
    sizes=sorted({k[0] for k in m0})
    l1=m0[(8192,1)]
    print(f"== {p}: seq stride1 at 8K {l1:.3f} ns -> {8/l1:.2f} GB/s ; seq line-stride 8K {m0[(8192,ls)]:.3f}")
    for s in [16384, 262144, 4194304, 33554432, 268435456]:
        print(f"   size {s>>10}K  seq_line {m0[(s,ls)]:.2f}  fy_line {m2[(s,ls)]:.2f}  ratio {m2[(s,ls)]/m0[(s,ls)]:.1f}  seq_s1 {m0[(s,1)]:.2f}")
    r=[m1[k]/m2[k] for k in m2 if k in m1 and k[1]==ls]
    ra=[m1[k]/m2[k] for k in m2 if k in m1]
    print(f"   sattolo/fy line-stride median {st.median(r):.4f} min {min(r):.3f} max {max(r):.3f}; all strides median {st.median(ra):.4f}")
    # stride saturation at 256MB FY and seq
    print("   256MB FY by stride:", ' '.join(f"{s}:{m2[(268435456,s)]:.0f}" for s in [1,2,4,8,16,32]))
    print("   256MB seq by stride:", ' '.join(f"{s}:{m0[(268435456,s)]:.1f}" for s in [1,2,4,8,16,32]))
    print("   512K seq by stride:", ' '.join(f"{s}:{m0[(524288,s)]:.2f}" for s in [1,2,4,8,16,32]))
