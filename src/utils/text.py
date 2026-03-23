"""文本处理工具模块。

提供常用的文本清洗、摘要、关键词提取等功能。
"""

import re
from collections import Counter
from typing import List, Tuple


def clean_text(text: str) -> str:
    """清洗文本内容。

    移除多余的空白字符、特殊字符等。

    Args:
        text: 原始文本

    Returns:
        清洗后的文本
    """
    if not text:
        return ""

    # 移除制表符、换行符（部分保留）
    text = re.sub(r"\t+", " ", text)
    text = re.sub(r" +", " ", text)

    # 移除行首行尾空白
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)

    # 移除多余空行
    text = re.sub(r"\n\s*\n", "\n\n", text)
    text = text.strip()

    return text


def extract_paragraphs(text: str) -> List[str]:
    """提取段落。

    Args:
        text: 原始文本

    Returns:
        段落列表
    """
    if not text:
        return []

    # 按两个或以上换行符分割段落
    paragraphs = re.split(r"\n\s*\n+", text)
    paragraphs = [p.strip() for p in paragraphs if p.strip()]

    return paragraphs


def extract_sentences(text: str) -> List[str]:
    """提取句子。

    Args:
        text: 原始文本

    Returns:
        句子列表
    """
    if not text:
        return []

    # 按句号、问号、感叹号等分割
    sentences = re.split(r"[。！？!?]+", text)
    sentences = [s.strip() for s in sentences if s.strip()]

    return sentences


def get_sentence_position(text: str, sentence: str) -> Tuple[int, int]:
    """获取句子在文本中的起始和结束位置。

    Args:
        text: 原始文本
        sentence: 目标句子

    Returns:
        (起始位置, 结束位置)，若未找到返回 (-1, -1)
    """
    if not text or not sentence:
        return (-1, -1)

    start = text.find(sentence)
    if start == -1:
        return (-1, -1)

    end = start + len(sentence)
    return (start, end)


def summarize_text(text: str, max_sentences: int = 3) -> str:
    """生成文本摘要（简单版本）。

    选择包含关键词的句子作为摘要。

    Args:
        text: 原始文本
        max_sentences: 最多保留的句子数

    Returns:
        摘要文本
    """
    if not text:
        return ""

    sentences = extract_sentences(text)
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    # 关键词权重
    keywords = [
        "主诉",
        "现病史",
        "既往史",
        "诊断",
        "治疗",
        "症状",
        "病情",
        "入院",
        "出院",
        "手术",
    ]

    # 计算句子分数
    scored_sentences = []
    for i, sentence in enumerate(sentences):
        score = 0
        for keyword in keywords:
            if keyword in sentence:
                score += 2
        # 优先选择前面的句子（通常更重要）
        score += max(0, max_sentences - i) * 0.1
        scored_sentences.append((i, score, sentence))

    # 排序并选择 top_sentences
    scored_sentences.sort(key=lambda x: x[1], reverse=True)
    top_sentences = scored_sentences[:max_sentences]
    top_sentences.sort(key=lambda x: x[0])  # 按原文顺序

    return " ".join(s[2] for s in top_sentences)


def extract_keywords(text: str, top_n: int = 10) -> List[Tuple[str, int]]:
    """提取关键词及出现次数。

    Args:
        text: 原始文本
        top_n: 返回前 N 个关键词

    Returns:
        (关键词, 出现次数) 列表
    """
    if not text:
        return []

    # 医疗领域常用词
    medical_stopwords = {
        "的",
        "了",
        "在",
        "是",
        "和",
        "与",
        "或",
        "即",
        "将",
        "后",
        "前",
        "中",
        "对",
        "为",
        "以",
        "于",
        "上",
        "下",
        "左右",
        "约",
        "余",
        "稍",
        "亦",
        "复",
        "又",
        "及",
        "并",
        "还",
        "之",
        "其",
        "这",
        "那",
        "该",
        "个",
        "本",
        "次",
        "每",
        "各",
        "某",
        "几",
        "多",
        "少",
        "大",
        "小",
        "近",
        "远",
        "高",
        "低",
        "强",
        "弱",
        "好",
        "坏",
        "有",
        "无",
        "存",
        "否",
        "能",
        "可能",
        "似乎",
        "好像",
        "仍",
        "已",
        "未",
        "曾",
        "要",
        "得",
        "地",
        "着",
        "过",
        "被",
        "把",
        "让",
        "教",
        "叫",
        "使",
        "令",
        "Imp",
    }

    # 分词（简单按空格和标点分割）
    # 提取所有中文词（连续的中文字符）
    chinese_words = re.findall(r"[\u4e00-\u9fa5]+", text)

    # 过滤停用词和过短的词
    filtered_words = [
        word for word in chinese_words if len(word) > 1 and word not in medical_stopwords
    ]

    # 统计词频
    word_counts = Counter(filtered_words)

    return word_counts.most_common(top_n)


def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
    """截断文本。

    Args:
        text: 原始文本
        max_length: 最大长度
        suffix: 后缀（截断时添加）

    Returns:
        截断后的文本
    """
    if not text:
        return ""

    if len(text) <= max_length:
        return text

    return text[: max_length - len(suffix)] + suffix


def normalize_patient_info(text: str) -> str:
    """标准化患者信息（脱敏处理）。

    Args:
        text: 原始文本

    Returns:
        标准化后的文本
    """
    if not text:
        return ""

    # 替换姓名
    text = re.sub(r"[\u4e00-\u9fa5]{2,4}某[a-z]?", "[PATIENT_NAME]", text)

    # 替换电话号码
    text = re.sub(r"1[3-9]\d{9}", "[PHONE]", text)

    # 替换身份证号（简化）
    text = re.sub(r"\d{17}[\dXx]", "[ID_CARD]", text)

    # 替换日期（简化）
    text = re.sub(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", "[DATE]", text)

    return text
