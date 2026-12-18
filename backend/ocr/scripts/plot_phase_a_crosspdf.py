"""Render scientific timing figures from the verified 100-page summary."""
import argparse
import json
import os
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    os.environ["MPLCONFIGDIR"]=str(args.report.resolve()/".mplconfig")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    summary=json.loads((args.report/"summary.json").read_text(encoding="utf-8"))
    documents=[d for d in summary["documents"] if d.get("paired_distinct_pages")]
    labels=[d["id"].split("_")[0]+f" ({d['successful_paired_distinct_pages']}/10)" for d in documents]
    valid=summary["successful_paired_distinct_pages"]
    baseline=[d["baseline"]["mean"] for d in documents]
    candidate=[d["candidate"]["mean"] for d in documents]
    plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,
                         "font.size":10,"axes.titleweight":"bold"})
    fig,ax=plt.subplots(figsize=(11,6.5),layout="constrained")
    y=list(range(len(labels)))
    ax.barh([v-.18 for v in y],baseline,height=.34,color="0.65",label="Baseline batch 4")
    ax.barh([v+.18 for v in y],candidate,height=.34,color="#19647e",label="Thử nghiệm batch 32")
    for i,(a,b) in enumerate(zip(baseline,candidate)):
        ax.text(a+.25,i-.18,f"{a:.2f}",va="center",fontsize=9)
        ax.text(b+.25,i+.18,f"{b:.2f}",va="center",fontsize=9)
    ax.set(yticks=y,yticklabels=labels,xlabel="Thời gian pha A (giây/trang)",ylabel="PDF — số cặp hoàn tất / 10 trang đã thử",
           title=f"Pha A: {valid} cặp hoàn tất trong 100 trang được chọn")
    ax.invert_yaxis();ax.set_xlim(0,max(baseline+candidate)*1.16);ax.grid(axis="x",alpha=.16);ax.set_axisbelow(True)
    ax.legend(loc="lower right",frameon=False)
    fig.text(.12,-.02,"Nguồn: BENCHMARK_RESULTS.csv · repetition 0 · 11/12/2026\nKhông gộp lượt lỗi, phiên SGN gián đoạn, lượt lặp và profiler vào mean; batch 32 chưa nghiệm thu.",fontsize=9,va="top")
    fig.savefig(args.report/"TIME_BY_PDF.png",dpi=170,bbox_inches="tight")
    plt.close(fig)

    names=["baseline","E01_virtual32"]
    means=[summary["aggregate"][c]["mean"] for c in names]
    n=[summary["aggregate"][c]["n"] for c in names]
    primary=[summary["stage_totals_seconds"][c]["primary_ocr"]/size for c,size in zip(names,n)]
    retry=[summary["stage_totals_seconds"][c]["fallback"]/size for c,size in zip(names,n)]
    other=[a-b-c for a,b,c in zip(means,primary,retry)]
    assert all(v>=0 for v in other),"Do not silently stack overlapping timers"
    fig,ax=plt.subplots(figsize=(10,4.4))
    fig.subplots_adjust(left=.23,bottom=.36,top=.85,right=.97)
    ax.barh([0,1],primary,color="#19647e",label="OCR chính (gồm detection và retry nội bộ)")
    ax.barh([0,1],retry,left=primary,color="#b08930",label="Nhận dạng bổ sung / retry vùng")
    ax.barh([0,1],other,left=[a+b for a,b in zip(primary,retry)],color="0.7",label="Render, layout, hậu xử lý và phần còn lại")
    ax.set(yticks=[0,1],yticklabels=["Baseline batch 4","Thử nghiệm batch 32"],xlabel="Thời gian trung bình (giây/trang)",ylabel="Cấu hình",
           title=f"Khâu nào chiếm thời gian trên cùng {valid} cặp hoàn tất?")
    ax.invert_yaxis();ax.grid(axis="x",alpha=.15);ax.set_axisbelow(True)
    ax.legend(loc="upper center",bbox_to_anchor=(.5,-.3),frameon=False,fontsize=9)
    fig.text(.1,.015,f"Nguồn: timer sản phẩm + wall clock · {valid} cặp r0 hoàn tất · 11/12/2026. Không đo pha B Docling.",fontsize=8)
    fig.savefig(args.report/"TIME_BY_STAGE.png",dpi=170,bbox_inches="tight")
    plt.close(fig)
    print(args.report/"TIME_BY_PDF.png")
    print(args.report/"TIME_BY_STAGE.png")


if __name__=="__main__":main()
