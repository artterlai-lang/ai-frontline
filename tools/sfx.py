import numpy as np
SR=44100
def env(n,a=0.005,d=1.0):
    t=np.arange(n)/SR
    return np.minimum(t/a,1)*np.exp(-t/d)
def bell(freq,dur=1.4,amp=0.5):
    n=int(SR*dur);t=np.arange(n)/SR
    y=np.sin(2*np.pi*freq*t)*1.0+0.35*np.sin(2*np.pi*freq*2.76*t)*np.exp(-t/0.25)+0.2*np.sin(2*np.pi*freq*5.4*t)*np.exp(-t/0.12)
    return amp*y*env(n,0.004,0.45)
def place(buf,sig,start):
    s=int(start*SR);e=min(len(buf),s+len(sig))
    buf[s:e]+=sig[:e-s]
def sting():   # 開場提示：上行三音小鈴
    b=np.zeros(int(SR*2.4))
    for k,f in enumerate([659.3,830.6,987.8]): place(b,bell(f,1.6,0.45),0.0+k*0.16)
    return b
def trans():   # 段落轉場：柔和單音＋短暫氣流
    b=np.zeros(int(SR*1.6))
    place(b,bell(440.0,1.4,0.38),0.12)
    rng=np.random.default_rng(7);n=int(SR*0.9)
    noise=rng.standard_normal(n)
    # 簡單低通（移動平均）做出氣流感
    k=np.ones(60)/60;noise=np.convolve(noise,k,'same')
    swell=np.sin(np.linspace(0,np.pi,n))**2
    place(b,noise*swell*0.55,0.0)
    return b
def outro(): # 收尾：下行三音
    b=np.zeros(int(SR*3.2))
    for k,f in enumerate([987.8,830.6,659.3,493.9]): place(b,bell(f,2.0,0.40),k*0.22)
    return b
def bed(seconds):
    # 柔和的長音墊底：幾組和弦慢慢輪替，低通、慢速顫動
    n=int(SR*seconds);t=np.arange(n)/SR
    chords=[[110.0,164.8,220.0,277.2,329.6],[87.3,130.8,174.6,220.0,261.6],[98.0,146.8,196.0,246.9,293.7],[110.0,164.8,207.7,261.6,329.6]]
    seg=12.0;y=np.zeros(n)
    for i in range(int(np.ceil(seconds/seg))+1):
        ch=chords[i%len(chords)]
        s=int(i*seg*SR);e=min(n,int((i+1)*seg*SR+SR*3))
        if s>=n: break
        tt=np.arange(e-s)/SR
        w=np.minimum(tt/3.0,1)*np.minimum((e-s)/SR-tt,3.0)/3.0
        w=np.clip(w,0,1)
        tone=sum(np.sin(2*np.pi*f*tt+0.7*i)+0.3*np.sin(2*np.pi*f*2*tt) for f in ch)/len(ch)
        y[s:e]+=tone*w
    y*=0.75+0.25*np.sin(2*np.pi*0.11*t)
    return y/np.max(np.abs(y))
