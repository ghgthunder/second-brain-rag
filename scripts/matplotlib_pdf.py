"""
用 matplotlib 生成 PDF 报告
无需额外依赖
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import json


def generate_pdf_report():
    """生成 PDF 评估报告"""

    # 读取最新的报告数据
    report_dir = Path("data/reports")
    json_files = sorted(report_dir.glob("report_*.json"))

    if not json_files:
        print("没有找到报告数据，请先运行 generate_report.py")
        return

    latest_report = json_files[-1]
    with open(latest_report, "r", encoding="utf-8") as f:
        data = json.load(f)

    results = data["results"]
    timestamp = data["timestamp"]

    pdf_path = report_dir / f"RAG评估报告_{datetime.now().strftime('%Y%m%d')}.pdf"

    with PdfPages(pdf_path) as pdf:
        # 第一页：封面
        fig = plt.figure(figsize=(8, 11))
        fig.patch.set_facecolor('white')

        plt.text(0.5, 0.8, 'Second Brain RAG',
                 ha='center', va='center', fontsize=24, fontweight='bold')
        plt.text(0.5, 0.7, '评估报告',
                 ha='center', va='center', fontsize=20)
        plt.text(0.5, 0.5, f'生成时间: {timestamp[:10]}',
                 ha='center', va='center', fontsize=14)
        plt.text(0.5, 0.4, f'测试用例: {len(results)} 个',
                 ha='center', va='center', fontsize=14)

        plt.axis('off')
        pdf.savefig(fig, bbox_inches='tight')
        plt.close()

        # 第二页：综合得分
        fig, ax = plt.subplots(figsize=(10, 6))

        questions = [r["question"][:20] + "..." for r in results]
        scores = [r["overall_score"] for r in results]
        colors = plt.cm.RdYlGn(np.array(scores))

        bars = ax.barh(questions, scores, color=colors)
        ax.set_xlim(0, 1)
        ax.set_xlabel("综合评分", fontsize=12)
        ax.set_title("RAG 回答质量 - 综合得分", fontsize=16, fontweight='bold')
        ax.axvline(x=0.6, color='red', linestyle='--', alpha=0.5, label="及格线")
        ax.axvline(x=0.8, color='green', linestyle='--', alpha=0.5, label="优秀线")
        ax.legend()

        for bar, score in zip(bars, scores):
            ax.text(score + 0.01, bar.get_y() + bar.get_height() / 2,
                    f"{score:.2f}", va='center', fontsize=10)

        plt.tight_layout()
        pdf.savefig(fig, bbox_inches='tight')
        plt.close()

        # 第三页：详细指标表格
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.axis('tight')
        ax.axis('off')

        # 准备表格数据
        headers = ["问题", "综合", "长度", "结构", "引用", "语言", "完整", "冗余"]
        table_data = []

        for r in results:
            row = [
                r["question"][:25] + "...",
                f"{r['overall_score']:.2f}",
                f"{r['metrics']['length']:.2f}",
                f"{r['metrics']['structure']:.2f}",
                f"{r['metrics']['citation']:.2f}",
                f"{r['metrics']['language']:.2f}",
                f"{r['metrics']['completeness']:.2f}",
                f"{r['metrics']['redundancy']:.2f}",
            ]
            table_data.append(row)

        table = ax.table(
            cellText=table_data,
            colLabels=headers,
            cellLoc='center',
            loc='center',
            colWidths=[0.3, 0.08, 0.08, 0.08, 0.08, 0.08, 0.08, 0.08]
        )

        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 2)

        # 设置表头颜色
        for i in range(len(headers)):
            table[(0, i)].set_facecolor('#4CAF50')
            table[(0, i)].set_text_props(weight='bold', color='white')

        # 根据分数设置行颜色
        for i, row in enumerate(table_data):
            score = float(row[1])
            if score >= 0.9:
                color = '#C8E6C9'  # 绿色
            elif score >= 0.7:
                color = '#FFF9C4'  # 黄色
            else:
                color = '#FFCCBC'  # 红色

            for j in range(len(headers)):
                table[(i + 1, j)].set_facecolor(color)

        plt.title("详细指标评分表", fontsize=16, fontweight='bold', pad=20)
        pdf.savefig(fig, bbox_inches='tight')
        plt.close()

        # 第四页：雷达图
        metrics = ["length", "structure", "citation", "language", "completeness", "redundancy"]
        metric_names = ["长度", "结构化", "引用", "语言", "完整", "冗余"]

        fig, axes = plt.subplots(1, min(len(results), 3), figsize=(15, 5),
                                 subplot_kw=dict(projection='polar'))

        if len(results) == 1:
            axes = [axes]

        angles = np.linspace(0, 2 * np.pi, len(metrics), endpoint=False).tolist()
        angles += angles[:1]

        for idx, (ax, result) in enumerate(zip(axes, results[:3])):
            values = [result["metrics"].get(m, 0) for m in metrics]
            values += values[:1]

            ax.plot(angles, values, 'o-', linewidth=2, color=plt.cm.Set2(idx))
            ax.fill(angles, values, alpha=0.25, color=plt.cm.Set2(idx))
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels(metric_names, size=9)
            ax.set_ylim(0, 1)
            ax.set_title(f"{result['question'][:15]}...", size=11, pad=15)
            ax.grid(True, alpha=0.3)

        plt.suptitle("多维度能力雷达图", fontsize=16, fontweight='bold', y=1.02)
        plt.tight_layout()
        pdf.savefig(fig, bbox_inches='tight')
        plt.close()

    print(f"PDF 报告已生成: {pdf_path}")


if __name__ == "__main__":
    import numpy as np

    generate_pdf_report()