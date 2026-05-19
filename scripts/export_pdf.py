from weasyprint import HTML, CSS

html_content = """
<h1>RAG 评估报告</h1>
<img src="data/reports/overall_scores_20260512_213148.png">
<img src="data/reports/radar_chart_20260512_213148.png">
"""

HTML(string=html_content).write_pdf("data/reports/report.pdf")