import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams['font.family']='DejaVu Sans'
steps=["1  Baseline (standard profiles)",
       "2  + AHU 18 °C, heat recovery 50 %, hot water",
       "3  + AHU supply 21 °C, kitchen loads ×0.5",
       "4  + Setpoint 22 °C, no night setback",
       "5  + Lecture-hall AHU year-round",
       "6  + AHU control priority (0 unmet hours)",
       "7  + Glazing g-value 0.60 → 0.40"]
nmbe=[52,44,28,8.4,4.5,5.8,-3.8]; cv=[56,50,36,17.8,15.5,16.8,14.1]
INK='#191919'; SEC='#666666'; GRID='#e7e7e7'; BASE='#c2c2c2'
BLUE='#84b9f3'; DARK='#1757ac'; BAND='#e8f6ea'; OK='#006c10'
fig,axs=plt.subplots(1,2,figsize=(12.5,6.6),dpi=150,sharey=True,gridspec_kw={'wspace':0.08})
y=list(range(len(steps)))[::-1]
for ax,vals,title,lim in [(axs[0],nmbe,'NMBE  (limit ±5 %)',(-5,5)),(axs[1],cv,'CV(RMSE)  (limit ≤15 %)',(0,15))]:
    ax.axvspan(lim[0],lim[1],color=BAND,zorder=0)
    for v in lim:
        if v!=0: ax.axvline(v,color=OK,lw=1.2,ls=(0,(4,3)),zorder=1)
    cols=[BLUE]*6+[DARK]
    ax.barh(y,vals,height=0.62,color=cols,zorder=2,edgecolor='white',linewidth=2)
    for yi,v,c in zip(y,vals,cols):
        ax.text(v+(1 if v>=0 else -1),yi,f"{v:+.1f} %" if ax is axs[0] else f"{v:.1f} %",
                va='center',ha='left' if v>=0 else 'right',fontsize=11,color=INK,
                fontweight='bold' if c==DARK else 'normal')
    ax.set_title(title,fontsize=13,color=INK,loc='left',pad=10)
    ax.axvline(0,color=BASE,lw=1)
    ax.set_xlim(-20 if ax is axs[0] else 0,66)
    ax.grid(axis='x',color=GRID,lw=0.8); ax.set_axisbelow(True)
    for s in ['top','right','left']: ax.spines[s].set_visible(False)
    ax.spines['bottom'].set_color(BASE)
    ax.tick_params(colors=SEC,labelsize=10,length=0)
    ax.xaxis.set_major_formatter(lambda x,_: f"{x:.0f} %")
axs[0].set_yticks(y); axs[0].set_yticklabels(steps,fontsize=11,color=INK)
fig.suptitle("Heating calibration against 4 years of monthly meter data (ASHRAE Guideline 14)",
             x=0.01,ha='left',fontsize=15,color=INK,fontweight='bold',y=0.995)
fig.text(0.01,0.925,"Each step adds one evidence-based change to the EnergyPlus model. Green band = Guideline 14 acceptance range.",
         fontsize=11,color=SEC)
fig.text(0.01,0.01,"Open-data workflow: Bavarian LoD2 → OpenStudio/EnergyPlus · Profiles: DIN/TS 18599-10:2025 · Weather: TMYx Nürnberg 2011–2025",
         fontsize=9.5,color=SEC)
plt.subplots_adjust(left=0.33,right=0.98,top=0.83,bottom=0.11)
fig.savefig('mhb_calibration_progress.png',facecolor='white')
