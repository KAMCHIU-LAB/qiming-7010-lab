"""Inputs and host-side reference for each real CPU0 experiment."""
import math
import random
import struct
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SCENES=ROOT.parent/"scenes"
# id, stable key, title, source/boundary, four exported fields
SPECS=[
(1,"console","中文硬件控制台","Mac 解析四条中文样例指令；实读实写板载 LED 的 GPIO 锁存器","操作码 参数 指令有效 灯输出"),
(2,"rhythm","节奏挑战","回放四个按键时间戳，板上判断误差；真人按键在反应力项目另有记录","时间_ms 实际间隔_ms 误差_ms 命中"),
(3,"reaction","反应力裁判","回放亮灯和按键时间戳，覆盖抢按、命中、超时；同目录外有真人游戏","亮灯_ms 按键_ms 时差_ms 判定码"),
(4,"status","桌面状态灯","Mac 实际运行成功/失败两个小进程；板子按退出码驱动用户灯","退出码 灯节拍 应闪次数 灯输出"),
(5,"voice","语音指令执行端","使用已转写的短句与置信度，验证低置信度和重复指令；没有采麦克风","意图码 置信度 已执行 总执行数"),
(6,"tutor","消抖电路私教","回放带短毛刺的开关触点序列，查看每个样本","原始电平 连续次数 稳定电平 按下次数"),
(7,"uart","UART 协议解码","回放构造的 8N1 线路采样，含一帧停止位错误；没有接外部串口","位序 线电平 移位结果 字节或错误"),
(8,"trigger","窄脉冲触发仪","回放带时间戳的边沿；Mac 本地网页显示，未通过板载网口传输","边沿_us 电平 脉宽_us 命中数"),
(9,"beat","桌面音乐灯效","从合成鼓点 PCM 提取真实包络，板上检测起拍并写 LED","包络 起拍 累计拍数 灯输出"),
(10,"arcade","街机碰壁调试","逐帧调试运动方向；完整 420 帧回放见 scenes/pong，未连接 HDMI","原位置 原速度 新位置 新速度"),
(11,"gesture","手势遥控","回放指尖坐标和置信度，验证确认与丢帧；没有通过摄像头识别","指尖间距 置信度 张手候选 已确认张手"),
(12,"motion","动作分类","三轴加速度样例，以 mg 为单位；规则分类，未接加速度计","运动幅度 上帧幅度 幅度变化 类别"),
(13,"sound","声音事件分类","回放安静、脉冲及交替 PCM 样例；无现场录音","绝对值和 过零次数 峰值 类别"),
(14,"image","图像梯度工作台","从程序生成的灰度测试图取 3×3 窗口，比对 Sobel 梯度","像素序号 横向梯度 纵向梯度 输出灰度"),
(15,"sensor","温度记录与阈值查询","回放温度时序，查进入高温的时刻，采用双阈值；无温度探头","秒 温度_十分度 报警状态 开始秒"),
(16,"fan","风扇振动频带监测","回放 32 Hz 采样的两种已知振动和静止片段；未接真实风扇","振动样本 4Hz相关值 8Hz相关值 频带_Hz"),
(17,"gimbal","桌面云台控制","回放目标位置，计算角度限幅和脉宽指令；没有发 PWM 或驱动舵机","位置误差 限速增量 角度 指令_us"),
(18,"counter","视觉过线计数","回放单个目标的中心坐标、丢帧和边界抖动；没有采集相机图像","横坐标 目标有效 之前区域 累计计数"),
(19,"neural","微型数字识别网络","Mac 训练 15 输入、10 输出的整数单层网络；板上识别 3×5 字模测试集","阶段 载入类别或最高分 偏移或分差 权重和或预测"),
(20,"sweep","自动实验台","同一段带毛刺信号，板上分别用 1、2、3 个连续采样作阈值","原始电平 连续次数 稳定电平 按下次数"),
(21,"gpio","实体按键观察","每一步都重新读板上 MIO11 与 MIO12，可按住按钮再点单步","MIO11 MIO12 通道 所选电平"),
(22,"synth","数字乐器观察","板上相位累加器，逐点比较三角波和方波；scenes/audio 生成 WAV","当前相位 相位增量 波形码 输出采样"),
(23,"crc","通信 CRC 观察","按字节输入标准校验串 123456789，最后应为 0x4B37","输入字节 原CRC 异或后 新CRC")]
CAT={s[1]:dict(id=s[0],key=s[1],name=s[2],source=s[3],fields=s[4].split()) for s in SPECS}

def signed(x): return x if x<2**31 else x-2**32

def digits():
    patterns=["111101101101111","010110010010111","111001111100111","111001111001111","101101111001001",
              "111100111001111","111100111101111","111001010010010","111101111101111","111101111001111"]
    return [sum((c=="1")<<i for i,c in enumerate(p)) for p in patterns]

def netdata():
    glyph=digits()
    # Train a multiclass perceptron on clean glyphs and one-bit variations.
    # Reserve the same pixel positions across all ten classes for testing.
    train=[(bits^(1<<j) if j>=0 else bits,k) for k,bits in enumerate(glyph) for j in [-1,0,2,3,5,7,9,11,12,14]]
    w=[[0]*16 for _ in glyph]; rng=random.Random(7010)
    totals=[[0]*16 for _ in glyph]
    for epoch in range(45):
        rng.shuffle(train)
        for bits,target in train:
            features=[2*((bits>>j)&1)-1 for j in range(15)]+[1]
            scores=[sum(p*q for p,q in zip(row,features)) for row in w]
            pred=scores.index(max(scores))
            if pred!=target:
                for i,value in enumerate(features):
                    w[target][i]+=value;w[pred][i]-=value
        for k,row in enumerate(w):
            for j,value in enumerate(row): totals[k][j]+=value
    scale=max(abs(v) for row in totals for v in row)/100
    w=[[round(v/scale) for v in row] for row in totals]
    assert max(abs(v) for r in w for v in r)<128
    tests=[(bits,k) for k,bits in enumerate(glyph)]+[(bits^(1<<j),k) for k,bits in enumerate(glyph) for j in [1,4,6,8,10,13]]
    return w,tests

def vectors(key):
    rows=[]; exp=[]
    def add(v,e): rows.append(tuple(v));exp.append(None if e is None else tuple(e))
    if key=="console":
        state=0
        for text in ["开灯","读灯","熄灯","来点别的","开灯","熄灯"]:
            op={"开灯":1,"熄灯":2,"读灯":3}.get(text,0)
            if op in (1,2):state=int(op==1)
            add((op,0,0,0),(op,0,int(bool(op)),state))
    elif key=="rhythm":
        last=0
        for i,(now,target) in enumerate([(0,0),(310,300),(600,300),(1220,600),(1840,500)]):
            delta=now-last; err=delta-target
            add((now,target,int(i>0),0),(now,delta,err,int(i>0 and abs(err)<=35)));last=now
        assert [r[2] for r in exp]==[0,10,-10,20,120]
    elif key=="reaction":
        for cue,press in [(1000,950),(2000,2344),(3500,3990),(4200,-1),(5000,8000),(5500,8501)]:
            dt=-1 if press<0 else press-cue
            add((cue,press,0,0),(cue,press,dt,2 if press<0 or dt>3000 else int(dt<0)))
    elif key=="status":
        for code in [0,7]:
            ret=subprocess.run([sys.executable,"-c",f"raise SystemExit({code})"]).returncode
            pulses=1 if ret==0 else 3
            for beat in range(6):add((ret,beat,0,0),(ret,beat,pulses,int(beat in range(0,2*pulses,2))))
    elif key=="voice":
        seen=None; total=0
        for phrase,conf,seq in [("开始",95,1),("开始",95,1),("停止",55,2),("停止",92,2),("其他",99,3)]:
            op={"开始":1,"停止":2}.get(phrase,0);ok=bool(op and conf>=80 and seq!=seen)
            if ok: seen=seq;total+=1
            add((op,conf,seq,0),(op,conf,int(ok),total))
    elif key in ("tutor","sweep"):
        seq=[0,0,1,0,1,1,1,1,0,0,0,1,0,0,0]
        totals=[]
        for threshold in ([3] if key=="tutor" else [1,2,3]):
            stable=hits=0
            for i,raw in enumerate(seq):
                start=i
                while start>0 and seq[start-1]==raw:start-=1
                run=i-start+1
                if run>=threshold and raw!=stable:hits+=raw;stable=raw
                add((raw,threshold,0,int(i==0)),(raw,run,stable,hits))
            totals.append(hits)
        assert totals==([1] if key=="tutor" else [3,1,1])
    elif key=="uart":
        for value,ok in [(0x41,1),(0xa5,1),(0x36,0)]:
            for i,bit in enumerate([0]+[(value>>j)&1 for j in range(8)]+[ok]):
                acc=value&((1<<min(8,i))-1)
                add((bit,i,0,0),(i,bit,acc,-1 if i<9 else value if ok else -2))
    elif key=="trigger":
        count=0
        for start,width in [(0,250),(1000,250),(2000,50),(3000,100),(4000,42)]:
            add((start,1,100,0),(start,1,-1,count))
            count+=width<100
            add((start+width,0,100,0),(start+width,0,width,count))
        assert count==2
    elif key=="beat":
        on=False;hits=0
        for volume in [4,9,72,63,18,7,89,38,5,95,84,9]:
            samples=[round(amp*volume) for amp in [0,.7,1,.5,0,-.7,-1,-.5]]
            env=max(map(abs,samples)); pulse=env>=50 and not on; on=env>=50;hits+=pulse
            add((env,50,0,0),(env,int(pulse),hits,int(pulse)))
    elif key=="arcade":
        pos=31;vel=1
        for i in range(43):
            p,v=pos,vel
            if pos+vel not in range(1,35):vel=-vel
            pos+=vel;add((31,1,0,int(i==0)),(p,v,pos,vel))
    elif key=="gesture":
        last=0;run=0;confirmed=0
        for p,q,conf in [(20,25,99),(20,54,99),(20,56,96),(20,55,20),(20,24,98),(20,24,99),(20,65,96),(22,65,98)]:
            gap=abs(p-q);candidate=int(conf>=80 and gap>=28)
            if conf<80:run=0
            else:
                run=run+1 if last==candidate else 1;last=candidate
                if run>=2:confirmed=candidate
            add((p,q,conf,0),(gap,conf,candidate,confirmed))
    elif key=="motion":
        prev=0
        for x,y,z in [(0,0,1000),(12,-8,1007),(200,80,1010),(230,-180,1040),(980,420,1400),(20,0,999)]:
            amp=abs(x)+abs(y)+abs(z-1000); jump=abs(amp-prev)
            add((x,y,z,0),(amp,prev,jump,0 if amp<100 else 2 if jump>650 else 1));prev=amp
    elif key=="sound":
        for vs in [(0,1,-1,0),(0,110,12,0),(75,-75,75,-75),(15,21,19,17),(-95,0,0,0)]:
            energy=sum(map(abs,vs));zc=sum((p<0)!=(q<0) for p,q in zip(vs,vs[1:])); peak=max(map(abs,vs))
            add(vs,(energy,zc,peak,0 if energy<32 else 2 if zc>=2 else 1 if peak>=70 else 3))
    elif key=="image":
        if str(SCENES) not in sys.path:
            sys.path.insert(0,str(SCENES))
        from vision.host import prepare
        img=prepare()
        for idx in [129,330,650,1400,2570,3600,6100,6900,8400,10600,11581]:
            r=[list(img[idx+k-1:idx+k+2]) for k in (-128,0,128)]
            gx=sum(ww*(a[2]-a[0]) for ww,a in zip((1,2,1),r))
            gy=sum(ww*(a-b) for ww,a,b in zip((1,2,1),r[2],r[0]))
            magnitude=min(255,abs(gx)+abs(gy))
            add([sum(b<<(8*j) for j,b in enumerate(a)) for a in r]+[idx],(idx,gx,gy,magnitude))
    elif key=="sensor":
        begin=None
        for i,temp in enumerate([218,225,246,254,251,247,241,238,245,258,239]):
            if temp>=250 and begin is None:begin=i*10
            if temp<=240:begin=None
            add((i*10,temp,250,240),(i*10,temp,int(begin is not None),begin if begin is not None else -1))
    elif key=="fan":
        for hz in (0,4,8):
            b=c=0
            for i in range(16):
                def ref(f):return 1 if (i*f)%32<16 else -1
                v=round(60*math.sin(2*math.pi*hz*(i+.5)/32)) if hz else 0
                b+=v*ref(4);c+=v*ref(8)
                add((v,ref(4),ref(8),int(i==0)+2*int(i==15)),(v,b,c,hz if i==15 else -1))
    elif key=="gimbal":
        angle=90
        for i,target in enumerate([90,135,160,160,159,158,150,145,145,145,145,145,145,145,145,72,23,20]):
            delta=target-90; step=max(-6,min(6,delta));angle=max(30,min(150,angle+step))
            add((target,90,6,int(i==0)),(delta,step,angle,1500+(angle-90)*8))
    elif key=="counter":
        side=total=0
        for x,seen in [(30,1),(48,1),(53,1),(49,1),(61,1),(62,1),(30,0),(60,1),(40,1),(44,1),(57,1)]:
            before=side
            if not seen:side=0
            elif x<=45:side=-1
            elif x>=55:
                total+=side==-1;side=1
            add((x,seen,0,0),(x,seen,before,total))
        assert total==2
    elif key=="neural":
        w,test=netdata()
        for k,weight in enumerate(w):
            for half in range(2):
                a=weight[half*8:half*8+8]
                p,q=struct.unpack("<ii",struct.pack("8b",*a))
                add((2*k+half,p,q,0),(0,k,8*half,sum(a)))
        for bits,label in test:
            features=[1 if bits&(1<<j) else -1 for j in range(15)]+[1]
            scores=[sum(a*b for a,b in zip(row,features)) for row in w]
            top=sorted(scores,reverse=True)
            add((-1,bits,label,0),(1,top[0],top[0]-top[1],scores.index(top[0])))
        assert sum(e[3]==r[2] for r,e in zip(rows,exp) if r[0]==-1)>=50
    elif key=="gpio":
        for i in range(10):add((i%2,0,0,0),None)
    elif key=="synth":
        phase=0
        for wave in (0,1):
            for i in range(12):
                val=(96 if phase<128 else -96) if wave else (phase*2-127 if phase<128 else 383-phase*2)
                add((29,wave,0,0),(phase,29,wave,val));phase=(phase+29)%256
    elif key=="crc":
        table=[]
        for i in range(256):
            cc=i
            for _ in range(8):cc=(cc>>1)^(0xa001 if cc&1 else 0)
            table.append(cc)
        c=65535
        for i,b in enumerate(b"123456789"):
            prev=c;c=(c>>8)^table[(c^b)&255]
            add((b,0,0,int(i==0)),(b,prev,prev^b,c))
        assert c==0x4b37
    return rows,exp

GUIDE={
"console":("操作码 参数 保留 保留","操作码 1 开灯、2 熄灯、3 查询。观察最后一列，它来自板上的 GPIO 输出锁存器。"),
"rhythm":("按键时刻 目标间隔 有效拍 保留","第 2 步的目标是 300 ms。实际间隔 310 ms，晚 10 ms；±35 ms 内记一次命中。"),
"reaction":("出题时刻 按键时刻 保留 保留","判定码 0 命中、1 抢按、2 超时；按键时刻 −1 表示一直没按。"),
"status":("进程退出码 节拍编号 保留 保留","退出码 0 闪一次，退出码 7 闪三次。在单步模式下灯会保持当前电平，直到放行。"),
"voice":("意图编号 置信度 消息序号 保留","开始、停止是两个固定意图。观察低置信度与重复序号如何被跳过。"),
"tutor":("原始电平 阈值 保留 重置","同一电平连续出现 3 次才承认变化；比较原始电平和稳定电平两列。"),
"uart":("线电平 位序 保留 保留","输出 −1 表示还在收位，−2 表示停止位错误。第一帧最后输出 65，即字符 A。"),
"trigger":("边沿时间 电平 阈值 保留","上升沿先记起点，下降沿才得到脉宽；小于 100 µs 才触发，等于阈值也会跳过。"),
"beat":("PCM包络 触发阈值 保留 保留","包络上穿阈值才算新的一拍。起拍这一检查点会写入板上 LED。"),
"arcade":("初始位置 初始速度 保留 重置","注意接近场地边缘时速度如何从 +1 变成 −1。"),
"gesture":("指尖一 指尖二 置信度 保留","关键点置信度过低时保留上一次确认；可信的同一姿势连续两帧才生效。"),
"motion":("X_mg Y_mg Z_mg 保留","输出 0 静止、1 运动、2 冲击。将重力基线从 Z 轴扣掉再比较幅度。"),
"sound":("PCM0 PCM1 PCM2 PCM3","类别 0 安静、1 脉冲、2 交替信号、3 其他；这些是用于观察规则的短窗口。"),
"image":("上行三像素 中行三像素 下行三像素 像素序号","每行三个灰度值打包成一个整数；输出为横纵梯度的绝对值之和，并限制在 255。"),
"sensor":("秒 温度十分度 上阈值 下阈值","250 代表 25.0 ℃。达到上阈值进入报警，降至下阈值退出；开始秒 −1 表示未报警。"),
"fan":("振动样本 低频参考 高频参考 窗口标志","窗口中间频带 −1 表示还在累加。窗口末比较两个相关值，输出 0、4 或 8 Hz。"),
"gimbal":("目标位置 中心位置 每步限幅 重置","留意位置误差很大时，角度每步最多改变 6°。末列是要下发的脉宽指令。"),
"counter":("横坐标 目标有效 保留 保留","待跟踪目标从 45 左侧穿到 55 右侧才计数；在中间抖动不会重复计。"),
"neural":("载入地址或负一 权重或像素 权重或标签 保留","前 20 步装入权重，后 70 步分类。阶段 1 时，末列是预测数字，第三列是第一名领先第二名的分数。"),
"sweep":("原始电平 消抖阈值 保留 重置","第 1、16、31 步分别开始一组，相同输入只改变阈值。每组最后一行是计数结果。"),
"gpio":("选择通道 保留 保留 保留","通道 0 选 MIO11，1 选 MIO12。先猜会改变哪列。松开采一行，按住同一用户键再采一行，最后松开核对。终端运行 python3 lab.py keys 可保存预测与实读。"),
"synth":("相位步长 波形码 保留 保留","波形码 0 为三角波、1 为方波；在趋势图选择“输出采样”就能比较形状。"),
"crc":("字节 保留 保留 重置","每行接收一个字节。最后一个字节是字符 9，对应新 CRC 0x4B37。")
}
for k,(inputs,hint) in GUIDE.items():
    CAT[k]["inputs"]=inputs.split(); CAT[k]["hint"]=hint
