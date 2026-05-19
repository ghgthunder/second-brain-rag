"""
自定义评估指标
"""

import re
from typing import Dict, List
from dataclasses import dataclass

import jieba

@dataclass
class EvalResult:
    """评估结果"""
    metric_name: str
    score: float
    details: str


class AnswerEvaluator:
    """
    回答质量评估器
    """

    def __init__(self):
        self.metrics = []

    def evaluate(self, question: str, answer: str, contexts: List[str]) -> Dict[str, EvalResult]:
        """执行所有评估"""
        return {
            "length": self._check_length(answer),
            "structure": self._check_structure(answer),
            "citation": self._check_citation(answer),
            "language": self._check_language(answer),
            "completeness": self._check_completeness(question, answer),
            "redundancy": self._check_redundancy(answer),
        }

    def _check_length(self, answer: str) -> EvalResult:
        """检查回答长度"""
        length = len(answer)

        if length < 50:
            score = 0.3
            details = f"过短 ({length} 字)，可能信息不足"
        elif length < 200:
            score = 0.8
            details = f"适中 ({length} 字)"
        elif length < 500:
            score = 1.0
            details = f"充实 ({length} 字)"
        else:
            score = 0.7
            details = f"过长 ({length} 字)，可能包含冗余信息"

        return EvalResult("回答长度", score, details)

    def _check_structure(self, answer: str) -> EvalResult:
        """检查结构化程度"""
        # 检查是否有列表、标题、分段
        has_list = bool(re.search(r'^\s*[\d\-\*•]', answer, re.MULTILINE))
        has_headers = bool(re.search(r'#{1,3}\s', answer))
        has_paragraphs = len(answer.split('\n\n')) > 1

        score = 0.0
        details = []

        if has_list:
            score += 0.3
            details.append("包含列表")
        if has_headers:
            score += 0.3
            details.append("包含标题")
        if has_paragraphs:
            score += 0.2
            details.append("分段清晰")
        if len(answer) > 100:
            score += 0.2
            details.append("内容充实")

        return EvalResult(
            "结构化程度",
            min(score, 1.0),
            "、".join(details) if details else "缺乏结构化"
        )

    def _check_citation(self, answer: str) -> EvalResult:
        """检查引用完整性"""
        # 检查 [来源: xxx] 或 [1] 等引用格式
        citations = re.findall(r'\[来源[：:]\s*([^\]]+)\]', answer)
        numbered_citations = re.findall(r'\[(\d+)\]', answer)

        total_citations = len(citations) + len(numbered_citations)

        if total_citations == 0:
            score = 0.0
            details = "无引用，可能存在幻觉风险"
        elif total_citations == 1:
            score = 0.5
            details = f"1 处引用"
        elif total_citations <= 3:
            score = 0.8
            details = f"{total_citations} 处引用"
        else:
            score = 1.0
            details = f"{total_citations} 处引用，引用充分"

        return EvalResult("引用完整性", score, details)

    def _check_language(self, answer: str) -> EvalResult:
        """检查语言质量"""
        # 检查中英文混杂、重复词、无意义内容
        chinese_ratio = len(re.findall(r'[\u4e00-\u9fff]', answer)) / len(answer) if answer else 0

        # 检查重复句子
        sentences = re.split(r'[。！？\n]', answer)
        unique_sentences = set(s.strip() for s in sentences if s.strip())
        repeat_ratio = 1 - len(unique_sentences) / len(sentences) if sentences else 0

        if chinese_ratio < 0.3:
            score = 0.4
            details = "中文内容偏少"
        elif repeat_ratio > 0.3:
            score = 0.5
            details = f"重复内容较多 ({repeat_ratio:.0%})"
        else:
            score = 0.9
            details = "语言流畅"

        return EvalResult("语言质量", score, details)

    def _check_completeness(self, question: str, answer: str) -> EvalResult:

        # 停用词列表
        stopwords = {'什么', '是', '的', '了', '和', '与', '如何', '怎么', '为什么'}

        # 提取问题关键词（过滤停用词和单字）
        question_words = set()
        for word in jieba.cut(question):
            word = word.strip().lower()
            if len(word) > 1 and word not in stopwords:
                question_words.add(word)

        # 提取回答关键词
        answer_words = set()
        for word in jieba.cut(answer):
            word = word.strip().lower()
            if len(word) > 1:
                answer_words.add(word)

        # 计算覆盖率
        if not question_words:
            return EvalResult("回答完整性", 1.0, "问题无有效关键词")

        overlap = question_words & answer_words
        coverage = len(overlap) / len(question_words)

        # 额外检查：回答是否直接回应问题类型
        question_type = ""
        if "什么" in question or "什么是" in question:
            question_type = "定义/概念"
        elif "区别" in question or "不同" in question:
            question_type = "对比"
        elif "如何" in question or "怎么" in question:
            question_type = "方法"

        # 根据问题类型检查回答是否包含对应内容
        type_bonus = 0.0
        if question_type == "定义/概念" and ("是" in answer or "指" in answer):
            type_bonus = 0.2
        elif question_type == "对比" and ("区别" in answer or "不同" in answer or "vs" in answer):
            type_bonus = 0.2
        elif question_type == "方法" and ("可以" in answer or "通过" in answer or "步骤" in answer):
            type_bonus = 0.2

        final_score = min(coverage + type_bonus, 1.0)

        if final_score < 0.3:
            details = f"覆盖率低 ({coverage:.0%})，未有效回应问题"
        elif final_score < 0.6:
            details = f"部分覆盖 ({coverage:.0%})"
        else:
            details = f"覆盖充分 ({coverage:.0%})"

        return EvalResult("回答完整性", final_score, details)


        # """检查回答完整性"""
        # # 简单检查：回答是否覆盖了问题的关键词
        # question_keywords = set(re.findall(r'\w{2,}', question.lower()))
        # answer_keywords = set(re.findall(r'\w{2,}', answer.lower()))
        #
        # overlap = question_keywords & answer_keywords
        # coverage = len(overlap) / len(question_keywords) if question_keywords else 0
        #
        # if coverage < 0.3:
        #     score = 0.3
        #     details = f"覆盖率低 ({coverage:.0%})，可能答非所问"
        # elif coverage < 0.6:
        #     score = 0.6
        #     details = f"部分覆盖 ({coverage:.0%})"
        # else:
        #     score = 0.9
        #     details = f"覆盖充分 ({coverage:.0%})"
        #
        # return EvalResult("回答完整性", score, details)

    def _check_redundancy(self, answer: str) -> EvalResult:
        """检查冗余度"""
        sentences = re.split(r'[。！？\n]', answer)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 10]  # 只比较长句

        if len(sentences) < 2:
            return EvalResult("冗余度", 1.0, "内容简洁")

        # 计算相似句子比例（放宽标准：80%以上相同才算重复）
        similar_count = 0
        for i, s1 in enumerate(sentences):
            for s2 in sentences[i + 1:]:
                # 使用更宽松的相似度：共享词汇比例
                words1 = set(jieba.cut(s1))
                words2 = set(jieba.cut(s2))

                if not words1 or not words2:
                    continue

                overlap = len(words1 & words2)
                similarity = overlap / max(len(words1), len(words2))

                if similarity > 0.8:  # 80% 以上相同才算重复
                    similar_count += 1

        redundancy = similar_count / len(sentences) if sentences else 0

        if redundancy > 0.5:
            score = 0.4
            details = f"冗余度较高 ({redundancy:.0%})"
        elif redundancy > 0.2:
            score = 0.7
            details = f"少量重复 ({redundancy:.0%})"
        else:
            score = 1.0
            details = "内容精炼"

        return EvalResult("冗余度", score, details)


    # def _check_redundancy(self, answer: str) -> EvalResult:
    #     """检查冗余度"""
    #     sentences = re.split(r'[。！？\n]', answer)
    #     sentences = [s.strip() for s in sentences if s.strip()]
    #
    #     if len(sentences) < 2:
    #         return EvalResult("冗余度", 1.0, "内容简洁")
    #
    #     # 计算相似句子比例
    #     similar_count = 0
    #     for i, s1 in enumerate(sentences):
    #         for s2 in sentences[i + 1:]:
    #             # 简单判断：共享 50% 以上词汇
    #             words1 = set(s1)
    #             words2 = set(s2)
    #             if len(words1 & words2) / max(len(words1), len(words2)) > 0.5:
    #                 similar_count += 1
    #
    #     redundancy = similar_count / len(sentences) if sentences else 0
    #
    #     if redundancy > 0.3:
    #         score = 0.4
    #         details = f"冗余度较高 ({redundancy:.0%})"
    #     elif redundancy > 0.1:
    #         score = 0.7
    #         details = f"少量重复 ({redundancy:.0%})"
    #     else:
    #         score = 1.0
    #         details = "内容精炼"
    #
    #     return EvalResult("冗余度", score, details)