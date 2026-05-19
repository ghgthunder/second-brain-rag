"""
生成 HTML 报告，用浏览器打开后打印为 PDF
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import json
from datetime import datetime


def generate_html_report():
    """生成 HTML 评估报告"""

    report_dir = Path("data/reports")
    json_files = sorted(report_dir.glob("report_*.json"))

    if not json_files:
        print("没有找到报告数据")
        return

    latest_report = json_files[-1]
    with open(latest_report, "r", encoding="utf-8") as f:
        data = json.load(f)

    results = data["results"]

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>RAG 评估报告</title>
        <style>
            body {{ font-family: 'Microsoft YaHei', sans-serif; margin: 40px; }}
            h1 {{ color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }}
            h2 {{ color: #34495e; margin-top: 30px; }}
            .summary {{ background: #ecf0f1; padding: 20px; border-radius: 8px; margin: 20px 0; }}
            table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
            th {{ background: #3498db; color: white; padding: 12px; text-align: left; }}
            td {{ padding: 10px; border-bottom: 1px solid #ddd; }}
            .score-high {{ background: #d5f4e6; }}
            .score-medium {{ background: #fff3cd; }}
            .score-low {{ background: #f8d7da; }}
            .metric {{ display: inline-block; margin: 5px; padding: 5px 10px; border-radius: 4px; }}
        </style>
    </head>
    <body>
        <h1>🧠 Second Brain RAG 评估报告</h1>
        <div class="summary">
            <p><strong>生成时间:</strong> {data['timestamp'][:10]}</p>
            <p><strong>测试用例:</strong> {len(results)} 个</p>
            <p><strong>平均得分:</strong> {sum(r['overall_score'] for r in results) / len(results):.2f}</p>
        </div>

        <h2>📊 详细评分</h2>
        <table>
            <tr>
                <th>问题</th>
                <th>综合</th>
                <th>长度</th>
                <th>结构</th>
                <th>引用</th>
                <th>语言</th>
                <th>完整</th>
                <th>冗余</th>
            </tr>
    """

    for r in results:
        score = r['overall_score']
        css_class = 'score-high' if score >= 0.8 else ('score-medium' if score >= 0.6 else 'score-low')

        html_content += f"""
            <tr class="{css_class}">
                <td>{r['question']}</td>
                <td><strong>{r['overall_score']:.2f}</strong></td>
                <td>{r['metrics']['length']:.2f}</td>
                <td>{r['metrics']['structure']:.2f}</td>
                <td>{r['metrics']['citation']:.2f}</td>
                <td>{r['metrics']['language']:.2f}</td>
                <td>{r['metrics']['completeness']:.2f}</td>
                <td>{r['metrics']['redundancy']:.2f}</td>
            </tr>
        """

    html_content += """
        </table>

        <h2>📈 评估维度说明</h2>
        <ul>
            <li><strong>回答长度:</strong> 信息密度控制，200-400字最佳</li>
            <li><strong>结构化程度:</strong> Markdown标题、数字列表、分段清晰</li>
            <li><strong>引用完整性:</strong> 每个观点标注来源，防止幻觉</li>
            <li><strong>语言质量:</strong> 中文流畅，技术术语保留英文</li>
            <li><strong>回答完整性:</strong> 覆盖问题核心概念</li>
            <li><strong>冗余度:</strong> 内容精炼，无重复信息</li>
        </ul>
    </body>
    </html>
    """

    html_path = report_dir / f"RAG评估报告_{datetime.now().strftime('%Y%m%d')}.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"HTML 报告已生成: {html_path}")
    print("请用浏览器打开，然后打印为 PDF（Ctrl+P → 另存为 PDF）")


if __name__ == "__main__":
    generate_html_report()