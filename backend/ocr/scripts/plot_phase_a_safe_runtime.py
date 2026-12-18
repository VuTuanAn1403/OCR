"""Export the paired page benchmark figure; no inference or benchmark timers."""
import argparse
import json
import os
from pathlib import Path

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args();root=args.report.resolve()
    os.environ["MPLCONFIGDIR"]=str(root/".mplconfig")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data=json.loads((root/"summary.json").read_text(encoding="utf-8"))
    docs=data["documents"];positions=list(range(len(docs)))
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10})
    fig,axis=plt.subplots(figsize=(11,7))
    for case,offset,color,label in [("baseline",-.18,"#A3A7AC","Đường thực thi gốc"),("candidate",.18,"#197486","Tối ưu giữ batch4 / FP32")]:
        values=[row[case]["mean"]for row in docs]
        bars=axis.barh([i+offset for i in positions],values,height=.33,color=color,label=label)
        axis.bar_label(bars,labels=[f"{value:.2f}"for value in values],padding=3,fontsize=9)
    axis.set_yticks(positions,[row["document"].split("_")[0]+" (3 trang)"for row in docs])
    axis.invert_yaxis();axis.set_xlabel("Thời gian pha A trung bình trên cùng trang (giây/trang)")
    axis.set_title("Tối ưu thực thi pha A: 30 trang có chủ đích / 10 PDF",pad=14,weight="bold")
    axis.set_xlim(0,max(row["baseline"]["mean"]for row in docs)*1.18)
    axis.grid(axis="x",alpha=.18);axis.set_axisbelow(True)
    axis.spines[["top","right"]].set_visible(False);axis.legend(loc="lower right",frameon=False)
    fig.subplots_adjust(left=.18,right=.98,top=.9,bottom=.17)
    fig.text(.18,.075,"Nguồn: BENCHMARK_RESULTS.csv · cặp r0 · model/weights/DPI/retry giữ nguyên.",fontsize=9)
    fig.text(.18,.043,"Không gộp warmup, lượt lặp hoặc 2 ca hồi quy bổ sung. COM có mẫu chậm hơn; không suy toàn bộ tài liệu.",fontsize=9)
    fig.savefig(root/"TIME_BY_PDF.png",dpi=170)
    plt.close(fig)
    print(root/"TIME_BY_PDF.png")

if __name__=="__main__":main()
