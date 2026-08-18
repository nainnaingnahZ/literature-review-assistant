# DeepResearch 评测与压测手册

本目录将“人工建立标准答案”和“程序运行、计算指标”严格分开。简历中只能使用真实服务、真实数据集得到的最终报告；`examples/` 和 `--mock` 结果只用于确认工具可用。

## 哪些步骤必须由你完成

以下工作依赖领域判断、账号授权或服务使用许可，程序不能替你完成。

### 1. 建立 RAG 标准答案（50–100 题）

打开 `templates/rag_questions.csv`，逐行完成：

1. `question`：填写真实用户会问的问题，避免只改关键词的重复题。
2. `knowledge_base_names`：填写已经导入项目的知识库名称；多个名称用 `|` 分隔。
3. 先在知识库原文中寻找足以回答问题的段落。
4. `relevant_doc_ids`：填写所有相关原文 ID；多个 ID 用 `|` 分隔。
5. `relevant_chunk_ids`：尽量填写相关分块 ID。这比只标文档 ID 更严格。
6. 找不到明确答案的问题不要纳入评测，也不要根据系统检索结果反向制作答案。

建议先标 20 题校准规则，再补足到 50–100 题。至少抽取 20% 样本让第二个人复核。

### 2. 标注文献筛选金标准

打开 `templates/screening_annotations.csv`：

1. 先固定一份明确的纳入/排除标准，可复制 `screening_criteria.example.txt` 修改。
2. 从真实检索结果中随机抽取候选文献，填写 `work_id/title/abstract`。
3. 标注员 A 独立填写 `annotator_a/reason_a`，只能填 `included` 或 `excluded`。
4. 标注员 B 在看不到 A 结果的情况下填写 `annotator_b/reason_b`。
5. 不一致的样本由第三人或两人讨论，最终写入 `adjudicated_label/adjudicated_reason`。

不要让标注员先看模型预测。程序会计算 Cohen's Kappa；Kappa 过低时，应先统一纳排标准再重标。

### 3. 标注 100 条“正文主张—参考文献”

打开 `templates/citation_support_annotations.csv`：

1. 从系统生成的综述中随机抽取 100 条带引用的事实性主张，不要只挑看起来正确的句子。
2. `claim` 填完整主张，`citation_id` 填引用 ID，`evidence/page` 填来源原文与页码。
3. 两名标注员分别填写 `annotator_a` 和 `annotator_b`，标签只能是：
   - `supported`：证据完整支持主张；
   - `partial`：只支持部分内容或主张存在轻微扩大；
   - `unsupported`：来源中找不到支持；
   - `contradicted`：来源与主张相反。
4. 对分歧进行裁决并填写 `adjudicated_label`。

报告同时给出严格支持率（仅 `supported`）和宽松支持率（`supported + partial`）。简历中应明确使用哪一种。

### 4. 提供密钥并确认压测许可

你需要准备有效的项目登录 Token、`DASHSCOPE_API_KEY`，以及按需使用的 `OPENALEX_API_KEY`、`NCBI_API_KEY`。真实学术网站通常有限流和使用条款；不要未经许可直接对第三方做 50/100 并发压测。

推荐做法是压测本项目的 `/literature/search` 接口，并让后端在测试环境使用缓存或 mock provider。若要测试真实上游，先查看服务配额，逐级从 5、10 并发提升，并设置请求总数和停止阈值。

PowerShell 临时设置密钥：

```powershell
$env:DASHSCOPE_API_KEY="你的密钥"
$env:OPENALEX_API_KEY="你的密钥"
$env:NCBI_API_KEY="你的密钥"
```

不要把密钥写入 CSV、报告、Git 或截图。

## 已实现、可由程序完成的步骤

以下命令均在项目根目录执行。

### 生成空白模板

```powershell
python backend/evaluation/generate_templates.py
```

模板默认包含 100 条 RAG、200 条筛选和 100 条引用标注空位。重新执行会覆盖模板，请先备份已经填写的数据。

### 收集 RAG 真实检索结果

先启动 Milvus，并把已标注文档导入对应知识库，然后执行：

```powershell
python backend/evaluation/run_rag_retrieval.py --gold backend/evaluation/templates/rag_questions.csv --mode direct --top-k 10 --output backend/evaluation/reports/rag_predictions.jsonl
```

该过程会调用项目现有向量检索和嵌入模型，输出每题的排序分块、相似度和延迟。若服务未启动或密钥无效，记录中会写入 `error`，不会伪造结果。

### 生成文献筛选预测

程序只读取 `work_id/title/abstract`，不会将人工标签发给模型：

```powershell
python backend/evaluation/run_screening_predictions.py --input backend/evaluation/templates/screening_annotations.csv --criteria backend/evaluation/screening_criteria.example.txt --output backend/evaluation/reports/screening_predictions.jsonl
```

正式测试前把示例纳排标准改为你的真实研究标准，并固定模型、温度和提示词。

### 计算全部质量指标

```powershell
python backend/evaluation/evaluate.py --rag-gold backend/evaluation/templates/rag_questions.csv --rag-predictions backend/evaluation/reports/rag_predictions.jsonl --screening-gold backend/evaluation/templates/screening_annotations.csv --screening-predictions backend/evaluation/reports/screening_predictions.jsonl --citation-gold backend/evaluation/templates/citation_support_annotations.csv --output backend/evaluation/reports/evaluation_report.json --markdown-output backend/evaluation/reports/evaluation_report.md
```

输出包括：

- RAG：HitRate@1/@3/@5/@10、MRR、覆盖率、平均与 P95 延迟；
- 文献筛选：Precision、Recall、F1、Accuracy、覆盖率、双人标注 Kappa；
- 引用：严格/宽松支持率、部分支持率、不支持率、矛盾率、引用存在率、Kappa。

### 学术检索接口压测

先用本地模拟服务验证压测程序：

```powershell
python backend/evaluation/load_test.py --mock --concurrency 50 100 --requests-per-level 200 --output backend/evaluation/reports/load_test_mock.json
```

再对已经启动的测试环境执行真实压测：

```powershell
python backend/evaluation/load_test.py --url http://127.0.0.1:8000/literature/search --token "登录后获得的JWT" --concurrency 50 100 --requests-per-level 500 --output backend/evaluation/reports/load_test_live.json
```

真实报告记录成功率、QPS、平均延迟、P50、P95、P99、最大延迟、状态码和错误样本。只有 `mode=live`、成功率达到预期且确实连接真实项目服务的报告可以用于简历。

## 建议的最终测试顺序

1. 固定代码版本、模型版本、知识库快照和纳排规则。
2. 完成人工盲标与分歧裁决。
3. 启动测试环境，执行 RAG 收集和筛选预测。
4. 运行统一指标计算，先检查覆盖率和错误记录，再引用质量指标。
5. 先 mock 验证压测工具，再进行 5/10 并发冒烟，最后进行 50/100 并发测试。
6. 至少重复压测 3 轮，预热结果单独记录；简历使用稳定阶段的中位数，并保留原始 JSON 报告。

## 工具自检

示例数据只验证公式和报告链路：

```powershell
python backend/evaluation/evaluate.py --rag-gold backend/evaluation/examples/rag_gold.csv --rag-predictions backend/evaluation/examples/rag_predictions.jsonl --screening-gold backend/evaluation/examples/screening_annotations.csv --screening-predictions backend/evaluation/examples/screening_predictions.jsonl --citation-gold backend/evaluation/examples/citation_support_annotations.csv --output backend/evaluation/reports/example_evaluation.json --markdown-output backend/evaluation/reports/example_evaluation.md
pytest -q backend/test/test_evaluation_metrics.py
```
