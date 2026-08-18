# DeepResearch 评测报告

## RAG 检索

| 指标 | 结果 |
|---|---:|
| sample_count | 3 |
| prediction_coverage | 1.0000 |
| mrr | 0.5000 |
| missing_prediction_count | 0 |
| missing_question_ids | [] |
| hit_rate_at_1 | 0.3333 |
| hit_rate_at_3 | 0.6667 |
| hit_rate_at_5 | 0.6667 |
| hit_rate_at_10 | 0.6667 |
| latency_ms | {"average": 42.666667, "p95": 51.0, "max": 51.0} |

## 候选文献筛选

| 指标 | 结果 |
|---|---:|
| sample_count | 4 |
| tp | 2 |
| fp | 1 |
| fn | 0 |
| tn | 1 |
| precision | 0.6667 |
| recall | 1.0000 |
| f1 | 0.8000 |
| accuracy | 0.7500 |
| annotated_count | 4 |
| prediction_coverage | 1.0000 |
| missing_prediction_count | 0 |
| missing_work_ids | [] |
| inter_annotator_kappa | 0.5000 |
| double_annotated_count | 4 |

## 引用支持度

| 指标 | 结果 |
|---|---:|
| sample_count | 4 |
| strict_support_rate | 0.2500 |
| broad_support_rate | 0.5000 |
| partial_support_rate | 0.2500 |
| unsupported_rate | 0.2500 |
| contradiction_rate | 0.2500 |
| citation_presence_rate | 1.0000 |
| label_counts | {"supported": 1, "partial": 1, "unsupported": 1, "contradicted": 1} |
| inter_annotator_kappa | 0.6667 |
| double_annotated_count | 4 |
