import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
SR=44100
def make_ir(rt60=0.32, seed=11):
    rng=np.random.default_rng(seed); n=int(SR*(rt60*1.1)); t=np.arange(n)/SR
    tail=rng.standard_normal(n)*np.exp(-6.91*t/rt60)
    tail=sosfilt(butter(2,6500,'lp',fs=SR,output='sos'),tail)
    tail[:int(0.008*SR)]=0
    ir=np.zeros(n); ir[0]=1.0
    for d,g in [(0.011,0.38),(0.017,0.30),(0.023,0.24),(0.031,0.18),(0.038,0.12)]:
        ir[int(d*SR)]+=g
    ir+=tail*0.09
    return ir
IR=make_ir()
def room(x, wet=0.16):
    y=fftconvolve(x,IR)
    d=np.zeros(len(y)); d[:len(x)]=x
    return d*(1-wet)+y*wet*1.8
def eq_match(x, ref_spec, src_spec, freqs):
    # 把 x 的長期頻譜調到接近 ref
    g=np.sqrt((ref_spec+1e-12)/(src_spec+1e-12)); g=np.clip(g,10**(-6/20),10**(6/20))
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR)
    X*=np.interp(f,freqs,g); return np.fft.irfft(X,len(x))
def avg_spec(segs):
    from scipy.signal import welch
    x=np.concatenate(segs); f,p=welch(x,SR,nperseg=4096)
    # 1/3 八度平滑
    out=np.zeros_like(p)
    for i,fc in enumerate(f):
        if fc<50: out[i]=p[i]; continue
        m=(f>fc/2**(1/6))&(f<fc*2**(1/6)); out[i]=p[m].mean()
    return f,out
