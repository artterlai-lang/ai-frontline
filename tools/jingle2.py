import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR=44100
rng=np.random.default_rng(7)
def lp(x,f,o=2): return sosfilt(butter(o,f,'lp',fs=SR,output='sos'),x)
def hp(x,f,o=2): return sosfilt(butter(o,f,'hp',fs=SR,output='sos'),x)
def kick(d=0.28):
    t=np.arange(int(SR*d))/SR; f=45+90*np.exp(-t*28); ph=2*np.pi*np.cumsum(f)/SR
    return np.sin(ph)*np.exp(-t*11)*1.0
def hat(d=0.06,o=False):
    n=int(SR*(0.22 if o else d)); t=np.arange(n)/SR
    return hp(rng.standard_normal(n),7000)*np.exp(-t*(18 if o else 70))*0.35
def clap(d=0.18):
    n=int(SR*d); t=np.arange(n)/SR; x=rng.standard_normal(n)
    env=sum(np.exp(-np.clip(t-o,0,None)*90)*(t>=o) for o in (0,0.012,0.024))
    return hp(lp(x,3500),900)*env*0.5*np.exp(-t*12)
def saw(f,t): return 2*((f*t)%1.0)-1
def pad(freqs,dur,amp=1.0):
    t=np.arange(int(SR*dur))/SR; x=0
    for f in freqs:
        for dt in (-0.004,0,0.005): x=x+saw(f*(1+dt),t)
    x=lp(x/ (3*len(freqs)),1600)
    env=np.minimum(t/0.35,1)*np.minimum((dur-t)/0.3,1); return amp*x*env
def bass(f,dur,amp=1.0):
    t=np.arange(int(SR*dur))/SR; x=np.sin(2*np.pi*f*t)+0.4*np.sin(2*np.pi*2*f*t)*np.exp(-t*4)
    return amp*x*np.exp(-t*2.2)*np.minimum(t/0.006,1)
def pluck(f,dur,amp=1.0,dec=6.0):
    t=np.arange(int(SR*dur))/SR
    s=np.sin(2*np.pi*f*t)+0.5*np.sin(2*np.pi*2*f*t)*np.exp(-t*4)+0.25*np.sin(2*np.pi*3*f*t)*np.exp(-t*8)+0.1*np.sin(2*np.pi*5.02*f*t)*np.exp(-t*14)
    return amp*s*np.exp(-t*dec)*np.minimum(t/0.003,1)
def jingle(total=4.6, bpm=112):
    n=int(SR*total); out=np.zeros(n); B=60/bpm
    def put(sig,at,g=1.0):
        i=int(at*SR); 
        if i>=n: return
        m=min(len(sig),n-i); out[i:i+m]+=sig[:m]*g
    # 和弦：C  G  Am  F（每個 2 拍）
    ch=[([261.63,329.63,392.0],65.41),([246.94,293.66,392.0],49.0),([220.0,261.63,329.63],55.0),([261.63,349.23,440.0],43.65)]
    for k,(fr,bf) in enumerate(ch):
        at=k*2*B
        put(pad(fr,2*B+0.25,0.30),at); put(bass(bf*2,2*B,0.55),at)
        # 琶音：16 分音符，往上再往下
        notes=[fr[0]*2,fr[1]*2,fr[2]*2,fr[1]*4,fr[2]*2,fr[1]*2,fr[0]*4,fr[1]*2]
        for j,f in enumerate(notes): put(pluck(f,0.7,0.30,dec=7),at+j*B/4,1.0)
    # 鼓：每拍一下大鼓，二四拍拍手，八分音符 hi-hat
    for beat in range(8):
        put(kick(),beat*B,0.95)
        if beat%2==1: put(clap(),beat*B,0.8)
        put(hat(),beat*B,0.8); put(hat(),beat*B+B/2,0.55)
    # 最後一拍前的上升掃頻 + 收尾音
    sw_start=6.0*B; sw=int(2*B*SR); t=np.arange(sw)/SR
    nz=hp(rng.standard_normal(sw),600)*np.linspace(0,1,sw)**2*0.35; put(nz,sw_start)
    put(pluck(1046.5,1.2,0.5,dec=3),8*B-0.02); put(pluck(1318.5,1.2,0.4,dec=3),8*B-0.02); put(kick(),8*B,0.9)
    # 小房間殘響（跟人聲同一個空間）由混音端統一加，這裡只做淡出
    fo=int(0.7*SR); out[-fo:]*=np.linspace(1,0,fo)**1.5; fi=int(0.005*SR); out[:fi]*=np.linspace(0,1,fi)
    return out/np.max(np.abs(out))
if __name__=='__main__':
    from scipy.io import wavfile
    j=jingle(); wavfile.write('jingle2_test.wav',SR,(j*0.8*32767).astype('int16')); print(len(j)/SR)
