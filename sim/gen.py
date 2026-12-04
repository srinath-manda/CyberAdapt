import os
import json, math, statistics as st, sys
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R=json.load(open(os.path.join(BASE_DIR, "..", "results", "sim_results.json")))
N=json.load(open(os.path.join(BASE_DIR, "..", "results", "native_results.json")))
OUT = os.path.abspath(os.path.join(BASE_DIR, "..", "paper")) + os.sep

def _save_fig(stem, tight=False):
    kw = {"bbox_inches": "tight"} if tight else {}
    figs_dir = os.path.join(OUT, "figs")
    os.makedirs(figs_dir, exist_ok=True)
    for ext, extra in [(".pdf", {}), (".png", {"dpi": 300})]:
        dst = os.path.join(figs_dir, stem + ext)
        tmp = os.path.join(figs_dir, f"._tmp_{stem}{ext}")
        plt.savefig(tmp, **{**kw, **extra})
        os.replace(tmp, dst)
SC=["L1_normal","L2_legit_brake","L3_moderate_brake","A1_false_brake","A2_false_accel","A3_stealth_ramp","A4_replay","A5_forged"]
SH=["L1","L2","L3","A1","A2","A3","A4","A5"]
VAR=[("D0_none","No protection"),("D1_crypto","Crypto gate only"),("D2_binary_hnom","Binary, $h_{\\rm nom}$"),("D2b_binary_hfail","Binary, $h_{\\rm fail}$"),("CA_full","CyberAdapt"),("CA_norevoke","\\quad w/o revocation"),("CA_fixedh","\\quad w/o dyn.\\ headway")]
M=lambda sc,v: R["main"][f"{sc}|{v}"]
mean=lambda sc,v,k: st.mean(r[k] for r in M(sc,v))
coll=lambda sc,v: sum(r["collision"] for r in M(sc,v))
def cnt(sc,v,k): return sum(r[k] is not None for r in M(sc,v))
def fmt(x): return (f"{x:.1f}" if x>=0 else f"$-${abs(x):.1f}")
# ---- tables
def cell(sc,v):
    c=coll(sc,v); return fmt(mean(sc,v,"min_gap"))+(f" [{c}]" if c else "")
L=["\\begin{table*}[!t]\\centering\\caption{Mean minimum inter-vehicle gap (m) over 20 seeds; brackets give the number of runs (out of 20) with a collision. L: legitimate scenarios, A: attacks.}\\label{tab:gap}\\small\\setlength{\\tabcolsep}{4pt}\\begin{tabular}{l"+"c"*8+"}\\toprule","Defence & "+" & ".join(SH)+"\\\\\\midrule"]
for v,n in VAR: L.append(n+" & "+" & ".join(cell(sc,v) for sc in SC)+"\\\\")
L.append("\\bottomrule\\end{tabular}\\end{table*}"); open(OUT+"tab_gap.tex","w").write("\n".join(L))
cs=["L1_normal","L2_legit_brake","L3_moderate_brake","A1_false_brake","A2_false_accel","A3_stealth_ramp"]
L=["\\begin{table}[!t]\\centering\\caption{Mean time gap (s) of vehicles 3--7 after $t=30$\\,s (platoon efficiency; lower is better). Scenarios with a collision are marked $^\\dagger$.}\\label{tab:hw}\\footnotesize\\setlength{\\tabcolsep}{2.5pt}\\begin{tabular}{l"+"c"*6+"}\\toprule","Defence & "+" & ".join(["L1","L2","L3","A1","A2","A3"])+"\\\\\\midrule"]
for v,n in VAR: L.append(n+" & "+" & ".join(f"{mean(sc,v,'mean_headway'):.2f}"+("$^\\dagger$" if coll(sc,v) else "") for sc in cs)+"\\\\")
L.append("\\bottomrule\\end{tabular}\\end{table}"); open(OUT+"tab_hw.tex","w").write("\n".join(L))
def dr(sc,v):
    fd=[r["first_det"] for r in M(sc,v) if r["first_det"] is not None]; rv=[r["rev"] for r in M(sc,v) if r["rev"] is not None]
    return (f"{st.mean(fd):.2f}\\,s ({len(fd)}/20)" if fd else "--"),(f"{st.mean(rv):.1f}\\,s ({len(rv)}/20)" if rv else "--")
L=["\\begin{table}[!t]\\centering\\caption{Detection delay ($S>0.5$ at the receiver of the attacked sender, measured from $t=20$\\,s) and trust-triggered revocation time (same origin). Counts give runs out of 20. In L2 and L3 nothing is attacked, so any entry is a false alarm; the braking starts at $t=30$\\,s, i.e.\\ 10\\,s on this scale.}\\label{tab:det}\\footnotesize\\setlength{\\tabcolsep}{2pt}\\begin{tabular}{llcc}\\toprule","Scenario & Variant & Detection & Revocation\\\\\\midrule"]
for sc,sh in (("A1_false_brake","A1"),("A2_false_accel","A2"),("A3_stealth_ramp","A3"),("L2_legit_brake","L2"),("L3_moderate_brake","L3")):
    for v,n in (("CA_full","CyberAdapt"),):
        d,r_=dr(sc,v); L.append(f"{sh} & {n} & {d} & {r_}\\\\")
L.append("\\bottomrule\\end{tabular}\\end{table}"); open(OUT+"tab_det.tex","w").write("\n".join(L))
J=lambda j,sc: R["jsweep"][f"{j}|{sc}"]
L=["\\begin{table}[!t]\\centering\\caption{Sensitivity to the jerk limit $J_{\\rm lim}$ (CyberAdapt, 20 seeds). Min $w$ is the mean over seeds of the lowest weight seen anywhere in the platoon; Coll.: runs with a collision; Rev.: runs in which the legitimate leader was revoked.}\\label{tab:jsweep}\\footnotesize\\setlength{\\tabcolsep}{2pt}\\begin{tabular}{rcccccc}\\toprule","$J_{\\rm lim}$ & L1 min $w$ & L2 min $w$ & L2 coll./rev. & L3 min $w$ & L3 rev. & A1 detected\\\\\\midrule"]
for j in ("3.0","6.0","10.0","15.0"):
    f=lambda sc,k: st.mean(r[k] for r in J(j,sc))
    rv=lambda sc: sum(r["rev"] is not None for r in J(j,sc))
    L.append(f"{float(j):.0f} & {min(r['minw'] for r in J(j,'L1_normal')):.2f} & {f('L2_legit_brake','minw'):.2f} & {sum(r['collision'] for r in J(j,'L2_legit_brake'))}/{rv('L2_legit_brake')} & {f('L3_moderate_brake','minw'):.2f} & {rv('L3_moderate_brake')}/20 & {sum(r['first_det'] is not None for r in J(j,'A1_false_brake'))}/20\\\\")
L.append("\\bottomrule\\end{tabular}\\end{table}"); open(OUT+"tab_j.tex","w").write("\n".join(L))
# ---- number macros
D={}
def put(name,val): D[name]=val
for sc,t in (("L1_normal","Lone"),("L2_legit_brake","Ltwo"),("L3_moderate_brake","Lthree"),("A1_false_brake","Aone"),("A2_false_accel","Atwo"),("A3_stealth_ramp","Athree"),("A4_replay","Afour"),("A5_forged","Afive")):
    for v,vt in (("D0_none","Dzero"),("D1_crypto","Done"),("D2_binary_hnom","Dtwo"),("D2b_binary_hfail","Dtwob"),("CA_full","CA"),("CA_norevoke","CAnr"),("CA_fixedh","CAfh")):
        put(f"gap{t}{vt}",fmt(mean(sc,v,"min_gap")).replace("$-$","$-$")); put(f"coll{t}{vt}",str(coll(sc,v))); put(f"vmin{t}{vt}",f"{mean(sc,v,'vmin'):.1f}"); put(f"hw{t}{vt}",f"{mean(sc,v,'mean_headway'):.2f}"); put(f"revn{t}{vt}",str(cnt(sc,v,"rev"))); put(f"minw{t}{vt}",f"{mean(sc,v,'minw'):.2f}")
        rv=[r["rev"] for r in M(sc,v) if r["rev"] is not None]; put(f"revt{t}{vt}",f"{st.mean(rv):.1f}" if rv else "--")
        fd=[r["first_det"] for r in M(sc,v) if r["first_det"] is not None]; put(f"det{t}{vt}",f"{st.mean(fd):.2f}" if fd else "--")
put("LoneCAminwAll",f"{min(r['minw'] for r in M('L1_normal','CA_full')):.2f}")
fa=[r["vmin"] for r in M("L1_normal","D2b_binary_hfail") if r["vmin"]<11]; put("LoneBinFalseRuns",str(len(fa))); put("LoneBinFalseVmin",f"{min(fa):.1f}--{max(fa):.1f}" if fa else "--")
# native crypto
for k,v in N.items():
    if isinstance(v,(int,float)) and not isinstance(v,bool): put("nat"+"".join(c for c in k.title().replace("_","") if c.isalpha()),f"{v:.2f}" if abs(v)>=1 else f"{v:.3f}")
put("natSpeedupSmbp",f"{N['naive_us']/N['smbp_w1_us']:.2f}"); put("natSpeedupVarVsNaive",f"{N['naive_us']/N['dalek_var_us']:.2f}"); put("natSpeedupFixedVsVar",f"{N['dalek_var_us']/N['dalek_fixed_us']:.1f}"); put("natSpeedupFixedVsNaive",f"{N['naive_us']/N['dalek_fixed_us']:.1f}")
put("natVerifyPerSecond",f"{1e6/N['zk_verify_us']:.0f}"); put("natClaimRatio",f"{N['zk_verify_us']/7.3:.1f}")
put("natBloomFp",f"{N['bloom_fp']}"); put("natBloomRate",f"{N['bloom_fp']/N['bloom_queries']*1e5:.2f}"); put("natBloomTheory",f"{N['bloom_theory']*1e5:.2f}")
with open(OUT+"nums.tex","w") as f:
    for k,v in D.items(): f.write("\\newcommand{\\%s}{%s}\n"%(k,v))
print(len(D),"macros")
# ---- figures
plt.rcParams.update({"font.family":"serif","font.size":7.5,"axes.linewidth":0.6,"lines.linewidth":1.0,"legend.fontsize":6.5,"legend.frameon":False})
S=np.linspace(0,1,200); a,b=8,0.45; w=np.clip((1+math.exp(-a*b))/(1+np.exp(a*(S-b))),0.05,1)
fig,ax=plt.subplots(1,2,figsize=(3.65,1.85))
ax[0].plot(S,w,color="#1b4f9c"); ax[0].set_xlabel("anomaly score $S$"); ax[0].set_ylabel("trust weight $w$"); ax[0].axhline(0.05,ls=":",c="grey",lw=0.6); ax[0].set_ylim(-0.02,1.15); ax[0].set_xlim(-0.05,1.06)
for sx,sy,va,dx,dy in [(0.0,1.0,"bottom",0.04,0.02),(0.5,0.412,"bottom",0.05,0.02),(1.0,0.05,"bottom",-0.22,0.06)]:
    ax[0].plot(sx,sy,"o",color="#d95f02",ms=3.2,zorder=5)
    ax[0].text(sx+dx,sy+dy,f"{sy:.2f}" if sx!=0.5 else "0.412",fontsize=6.2,va=va,color="#222")
ww=np.linspace(0,1,100); ax[1].plot(ww,0.6+(1-ww)*1.0,color="#d95f02"); ax[1].set_xlabel("trust weight $w$"); ax[1].set_ylabel("headway $h$ (s)"); ax[1].set_ylim(0.5,1.7)
plt.tight_layout(pad=0.5, w_pad=1.0); _save_fig("mapping", tight=True); plt.close()
import sim
col={"D0_none":"#7f7f7f","D2_binary_hnom":"#d95f02","D2b_binary_hfail":"#d95f02","CA_full":"#1b4f9c"}
lab={"D0_none":"No protection","D2_binary_hnom":"Binary switch","D2b_binary_hfail":"Binary switch","CA_full":"CyberAdapt"}
def panel(scen,vs,idx,fn,xlim,shade=None,ylab=("gap","speed","w")):
    fig,ax=plt.subplots(3,1,figsize=(3.5,3.6),sharex=True)
    for v in vs:
        tr=sim.run(v,scen,1,trace=True)["trace"]; t=[r[0] for r in tr]
        g_raw=[r[idx[0]] for r in tr]
        g_clip=[max(0.0, g) for g in g_raw]
        lw=2.0 if (v=="D0_none" and "L2" in scen) else 1.0
        alpha=0.55 if (v=="D0_none" and "L2" in scen) else 1.0
        ax[0].plot(t,g_clip,color=col[v],lw=lw,alpha=alpha,label=lab[v])
        hit=next((k for k,g in enumerate(g_raw) if g<=0.0), None)
        if hit is not None:
            ax[0].plot(t[hit],0.0,marker="x",color=col[v],ms=5.5,mew=1.4,zorder=6)
        ax[1].plot(t,[r[idx[1]] for r in tr],color=col[v],lw=lw,alpha=alpha)
        ax[2].plot(t,[r[idx[2]] for r in tr],color=col[v],lw=lw,alpha=alpha)
    ax[0].set_ylabel(ylab[0]); ax[1].set_ylabel(ylab[1]); ax[2].set_ylabel(ylab[2]); ax[2].set_xlabel("time (s)"); ax[0].set_xlim(*xlim)
    leg_loc=(0.55, 0.07) if "L2" in scen else "best"
    ax[0].legend(loc=leg_loc, frameon=True, facecolor="white", framealpha=0.92, edgecolor="none")
    for a_ in ax:
        if shade: a_.axvspan(*shade,color="#fde0dd",lw=0)
        else: a_.axvline(20,ls=":",c="k",lw=0.6)
    ax[0].axhline(0,c="k",lw=0.5)
    top0=ax[0].get_ylim()[1]
    ax[0].set_ylim(-0.6, top0)
    plt.tight_layout(pad=0.4); _save_fig(fn[:-4], tight=False); plt.close()
panel("A2_false_accel",("D0_none","D2b_binary_hfail","CA_full"),(1,2,3),"a2.pdf",(0,60),None,("gap 2$\\to$3 (m)","speed of veh. 3 (m/s)","effective $w$"))
panel("L2_legit_brake",("D0_none","D2_binary_hnom","CA_full"),(4,8,7),"l2.pdf",(20,60),(30,32.2),("gap 0$\\to$1 (m)","speed of veh. 1 (m/s)","effective $w$ (veh. 1)"))

# ---- Fig 5: Lemma 1 Bode attenuation + Bounded-CUSUM/EWMA (0.4 m/s^2 0.1 Hz sine)
import cmath
oms = np.logspace(-2, 0.35, 450)
kp, kd, kff, tau, tc = 0.2, 0.7, 1.0, 0.1, 0.02
def mag_H(om, w, h):
    s = 1j * om
    num = w * kff * (s**2) * cmath.exp(-tc * s) + kd * s + kp
    den = (s**2) * (tau * s + 1.0) + (kd * s + kp) * (1.0 + h * s)
    return abs(num / den)

fig, ax = plt.subplots(1, 2, figsize=(4.35, 2.05))
for lbl, wv, hv, col_, ls_ in [
    ("$w=1, h=0.6$ s", 1.0, 0.6, "#1b4f9c", "-"),
    ("$w=0, h=0.6$ s", 0.0, 0.6, "#d95f02", "-."),
    ("$w=0, h=1.1$ s", 0.0, 1.1, "#7570b3", "--"),
    ("$w=0, h=1.6$ s", 0.0, 1.6, "#1b9e77", "-"),
]:
    ax[0].semilogx(oms, [mag_H(om, wv, hv) for om in oms], color=col_, ls=ls_, label=lbl)
ax[0].axhline(1.0, ls=":", color="k", lw=0.6)
ax[0].set_xlabel("$\\omega$ (rad/s)")
ax[0].set_ylabel("$|H_i(j\\omega; w, h)|$")
ax[0].set_ylim(0.84, 1.18)
ax[0].set_title("(a) Lemma 1 $L_2$ attenuation", fontsize=7.3)
ax[0].legend(loc="lower left", frameon=False, fontsize=6.2, handlelength=1.2, handletextpad=0.4, borderpad=0.25)

sine_inj = lambda t: 0.4 * math.sin(2.0 * math.pi * 0.1 * (t - 20.0)) if t >= 20.0 else 0.0
tr_base = sim.run("CA_full", "L1_normal", 1, trace=True, attack_injector=sine_inj, cusum=False)["trace"]
tr_cus  = sim.run("CA_full", "L1_normal", 1, trace=True, attack_injector=sine_inj, cusum=True)["trace"]
ax[1].plot([r[0] for r in tr_base], [r[3] for r in tr_base], color="#7f7f7f", ls="--", label="CA (no CUSUM)")
ax[1].plot([r[0] for r in tr_cus],  [r[3] for r in tr_cus],  color="#1b4f9c", label="CA + Bounded-CUSUM + E")
ax[1].axvline(20, ls=":", color="k", lw=0.6)
ax[1].set_xlim(15, 70)
ax[1].set_ylim(-0.06, 1.38)
ax[1].set_yticks([0.0, 0.25, 0.50, 0.75, 1.00])
ax[1].set_xlabel("time (s)")
ax[1].set_ylabel("effective $w$ (veh. 3)")
ax[1].set_title("(b) 0.4 m/s$^2$, 0.1 Hz sine", fontsize=7.3)
ax[1].legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.9, edgecolor="none", fontsize=6.1, handlelength=1.1, handletextpad=0.35, borderpad=0.2)
plt.tight_layout(pad=0.45, w_pad=1.2)
_save_fig("freq_cusum", tight=True)
plt.close()

# ---- Fig 6: Radar-CBF (stealth +1.15 m/s^2 + L2) & Radar Guard (+8 m range spoof + L2)
fig, ax = plt.subplots(1, 2, figsize=(3.9, 1.95))
stealth_inj = lambda t: 1.15 if t >= 20.0 else 0.0
tr_nocbf = sim.run("CA_full", "L2_legit_brake", 1, trace=True, cbf=False, attack_injector=stealth_inj)["trace"]
tr_cbf   = sim.run("CA_full", "L2_legit_brake", 1, trace=True, cbf=True,  attack_injector=stealth_inj)["trace"]
t_a0 = [r[0] for r in tr_nocbf]; g_a0 = [r[1] for r in tr_nocbf]
ax[0].plot(t_a0, [max(0.0, g) for g in g_a0], color="#d95f02", ls="--", label="No CBF")
hit_a0 = next((k for k, g in enumerate(g_a0) if g <= 0.0), None)
if hit_a0 is not None:
    ax[0].plot(t_a0[hit_a0], 0.0, marker="x", color="#d95f02", ms=5.5, mew=1.4, zorder=6)
ax[0].plot([r[0] for r in tr_cbf],   [max(0.0, r[1]) for r in tr_cbf],   color="#1b4f9c", label="Radar-CBF")
ax[0].axhline(0.0, color="k", lw=0.5)
ax[0].axhline(0.8, color="#1b9e77", ls=":", lw=0.7, label="$d_{\\min}=0.8$ m")
ax[0].axvspan(30, 32.2, color="#fde0dd", lw=0)
ax[0].set_xlim(24, 52)
ax[0].set_ylim(-0.7, 15.2)
ax[0].set_xlabel("time (s)")
ax[0].set_ylabel("gap $2\\to 3$ (m)")
ax[0].set_title("(a) Stealth +1.15 m/s$^2$ + L2", fontsize=7.3)
ax[0].legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.92, edgecolor="none", fontsize=6.4)

tr_noguard = sim.run("CA_full", "L2_legit_brake", 1, trace=True, cbf=True, radar_spoof="range", radar_guard=False)["trace"]
tr_guard   = sim.run("CA_full", "L2_legit_brake", 1, trace=True, cbf=True, radar_spoof="range", radar_guard=True)["trace"]
t_b0 = [r[0] for r in tr_noguard]; g_b0 = [r[1] for r in tr_noguard]
ax[1].plot(t_b0, [max(0.0, g) for g in g_b0], color="#d95f02", ls="--", label="Unguarded")
hit_b0 = next((k for k, g in enumerate(g_b0) if g <= 0.0), None)
if hit_b0 is not None:
    ax[1].plot(t_b0[hit_b0], 0.0, marker="x", color="#d95f02", ms=5.5, mew=1.4, zorder=6)
ax[1].plot([r[0] for r in tr_guard],   [max(0.0, r[1]) for r in tr_guard],   color="#1b4f9c", label="Radar Guard")
ax[1].axhline(0.0, color="k", lw=0.5)
ax[1].axvspan(30, 32.2, color="#fde0dd", lw=0)
ax[1].set_xlim(24, 52)
ax[1].set_ylim(-0.7, 15.2)
ax[1].set_xlabel("time (s)")
ax[1].set_ylabel("gap $2\\to 3$ (m)")
ax[1].set_title("(b) +8 m range spoof + L2", fontsize=7.3)
ax[1].legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.92, edgecolor="none", fontsize=6.4)
plt.tight_layout(pad=0.45, w_pad=1.2)
_save_fig("cbf_radar_guard", tight=True)
plt.close()
